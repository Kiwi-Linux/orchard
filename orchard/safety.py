"""Update safety: release-critical bug warnings (Testing/Sid) and undoing the last update.

Bug warnings ask Debian's bug tracker (bugs.debian.org, via python3-debianbts) about
open critical/grave/serious bugs in the versions an upgrade would install.
Undo uses the pre/post Btrfs snapshots that snapper's apt hook takes around every
apt run, and `snapper undochange` (run by orchard-helper as root).
"""
import json
import os
import re
import subprocess
import time

RC_SEVERITIES = ["critical", "grave", "serious"]
HISTORY = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"),
                       "kiwi-orchard", "history.json")
_C = dict(os.environ, LC_ALL="C")


def branch():
    """The Debian branch Kiwi follows: 'stable', 'testing', 'sid' or '' if unknown."""
    for cmd in (["kiwi-branch", "get"], ["/usr/sbin/kiwi-branch", "get"]):
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            continue
        if out in ("stable", "testing", "sid"):
            return out
    return ""


def wants_bug_check():
    return branch() in ("testing", "sid")


# --- release-critical bugs -------------------------------------------------------------

def _vercmp(a, b):
    """dpkg version comparison: <0, 0, >0."""
    try:
        import apt_pkg
        apt_pkg.init_system()
        return apt_pkg.version_compare(a, b)
    except ImportError:
        if a == b:
            return 0
        lt = subprocess.run(["dpkg", "--compare-versions", a, "lt", b]).returncode == 0
        return -1 if lt else 1


def _sources(updates):
    """{source package: [(binary, new version)]} for [(binary, old, new)]."""
    if not updates:
        return {}
    r = subprocess.run(["apt-cache", "show", "--no-all-versions"] + [f"{p}={new}" for p, _, new in updates],
                       capture_output=True, text=True, env=_C)
    src = {}
    pkg = ver = source = None
    for line in r.stdout.splitlines() + [""]:
        if line.startswith("Package: "):
            pkg, source = line[9:].strip(), None
        elif line.startswith("Version: "):
            ver = line[9:].strip()
        elif line.startswith("Source: "):
            source = line[8:].split()[0]
        elif not line.strip() and pkg:
            src.setdefault(source or pkg, []).append((pkg, ver))
            pkg = None
    return src


def _affects(bug, version):
    """Does an open bug apply to this source version? (found at or before it, not fixed since)"""
    found = [v.split("/")[-1] for v in bug.found_versions]
    fixed = [v.split("/")[-1] for v in bug.fixed_versions]
    if not found:
        return True                      # no version info: assume it applies
    try:
        older_found = [f for f in found if _vercmp(f, version) <= 0]
        if not older_found:
            return False                 # only found in newer versions than this one
        newest_found = max(older_found, key=lambda v: _Ver(v))
        return not any(_vercmp(newest_found, x) < 0 <= _vercmp(version, x) for x in fixed)
    except Exception:
        return True


class _Ver:
    def __init__(self, v):
        self.v = v

    def __lt__(self, other):
        return _vercmp(self.v, other.v) < 0


def rc_bugs(updates, timeout=90):
    """Open release-critical bugs in the versions `updates` [(pkg, old, new)] would install.

    Returns [{"package", "version", "bug", "severity", "title", "url"}]; raises OSError when
    the bug tracker can't be reached."""
    try:
        import debianbts
    except ImportError as e:
        raise OSError("python3-debianbts is not installed") from e
    import socket
    socket.setdefaulttimeout(timeout)
    by_src = _sources(updates)
    if not by_src:
        return []
    ids = []
    names = sorted(by_src)
    for i in range(0, len(names), 100):          # keep each request a reasonable size
        ids += debianbts.get_bugs(src=names[i:i + 100], severity=RC_SEVERITIES, status="open")
    res = []
    for i in range(0, len(ids), 200):
        for b in debianbts.get_status(ids[i:i + 200]):
            if b.done or getattr(b, "archived", False):
                continue
            srcs = [s.strip() for s in (b.source or "").split(",") if s.strip()]
            filed = {p.strip() for p in (b.package or "").split(",")}
            for s in srcs or [b.package]:
                # credit the bug to the binary package it was filed against, if that one is updated
                cands = by_src.get(s, [])
                cands = [c for c in cands if c[0] in filed] or cands
                for pkg, ver in cands:
                    if _affects(b, ver):
                        res.append({"package": pkg, "version": ver, "bug": b.bug_num, "severity": b.severity,
                                    "title": b.subject, "url": f"https://bugs.debian.org/{b.bug_num}"})
    seen, out = set(), []
    for r in sorted(res, key=lambda r: (RC_SEVERITIES.index(r["severity"]) if r["severity"] in RC_SEVERITIES
                                        else 9, r["package"])):
        if r["bug"] not in seen:                  # one line per bug
            seen.add(r["bug"])
            out.append(r)
    return out


# --- undo -------------------------------------------------------------------------------

def last_change():
    """The newest apt snapshot pair: {"pre", "post", "date"} or None.

    Listing goes through snapperd, which allows members of the sudo group
    (ALLOW_GROUPS in /etc/snapper/configs/root), so no password is needed."""
    try:
        r = subprocess.run(["snapper", "--jsonout", "-c", "root", "list"], capture_output=True, text=True,
                           timeout=20, env=_C)
        data = json.loads(r.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    snaps = data.get("root", []) if isinstance(data, dict) else []
    for s in reversed(snaps):
        if s.get("type") == "post" and (s.get("description") or "").strip() == "apt":
            pre, post = int(s.get("pre-number")), int(s.get("number"))
            if any((x.get("description") or "") == f"before undoing update {pre}..{post}" for x in snaps):
                return None              # already undone (orchard-helper leaves this marker)
            return {"pre": pre, "post": post, "date": s.get("date", "")}
    return None


def record_update(packages):
    """Remember what Orchard is about to update, so the undo button can say what it undoes."""
    try:
        os.makedirs(os.path.dirname(HISTORY), exist_ok=True)
        with open(HISTORY, "w") as f:
            json.dump({"time": time.time(), "packages": packages}, f)
    except OSError:
        pass


def recorded_update(since):
    """Packages recorded by record_update() at or after `since` (epoch seconds), else []."""
    try:
        with open(HISTORY) as f:
            h = json.load(f)
        return h.get("packages", []) if h.get("time", 0) >= since - 120 else []
    except (OSError, ValueError):
        return []


def snapshot_epoch(date):
    """Epoch seconds of a snapper date string ('2026-12-04 06:32:28'), or 0."""
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)[ T](\d\d):(\d\d):(\d\d)", date or "")
    if not m:
        return 0
    return time.mktime(tuple(int(x) for x in m.groups()) + (0, 0, -1))
