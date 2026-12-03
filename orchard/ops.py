"""Commands behind Orchard's actions: apt through orchard-helper, Flatpak directly."""
import os
import re
import shutil
import subprocess

HELPER = "/usr/libexec/kiwi-orchard/orchard-helper"
PCT_RE = re.compile(r"(\d{1,3})%")


def _root(cmd):
    return cmd if os.geteuid() == 0 else ["pkexec"] + cmd


def apt_cmd(action, pkgs=(), json=True):
    helper = os.environ.get("ORCHARD_HELPER", HELPER)
    return _root([helper] + (["--json"] if json else []) + [action] + list(pkgs))


def flatpak_cmd(action, ids=(), remote="flathub", installation="system"):
    base = ["flatpak"]
    inst = ["--user"] if installation == "user" else ["--system"]
    if action == "install":
        return base + ["install", *inst, "-y", "--noninteractive", remote, *ids]
    if action == "remove":
        return base + ["uninstall", *inst, "-y", "--noninteractive", *ids]
    if action == "upgrade":
        return base + ["update", "-y", "--noninteractive"]
    if action == "refresh":
        return base + ["update", "--appstream"]
    if action == "cleanup":
        return base + ["uninstall", "--unused", "-y", "--noninteractive"]
    raise ValueError(action)


def has_flatpak():
    return shutil.which("flatpak") is not None


def command_for(action, variant):
    """The command that applies action ('install' | 'remove') to one catalog variant."""
    if variant["kind"] == "apt":
        return apt_cmd(action, [variant["ref"]])
    remote = variant.get("origin") or "flathub"
    return flatpak_cmd(action, [variant["id"]], remote=remote, installation=variant.get("installation", "system"))


# --- updates ------------------------------------------------------------------------

def apt_upgradable():
    """[(package, old version, new version)] that `full-upgrade` would install."""
    r = subprocess.run(["apt-get", "-s", "-q", "full-upgrade"], capture_output=True, text=True,
                       env=dict(os.environ, LC_ALL="C"))
    res = []
    for line in r.stdout.splitlines():
        # Inst libfoo [1.0-1] (1.1-1 Debian:testing [amd64])
        m = re.match(r"Inst (\S+) (?:\[(\S+)\] )?\((\S+)", line)
        if m:
            res.append((m.group(1), m.group(2) or "", m.group(3)))
    return res


def flatpak_upgradable():
    """[(app id, name, new version)]"""
    if not has_flatpak():
        return []
    r = subprocess.run(["flatpak", "remote-ls", "--updates", "--columns=application,name,version"],
                       capture_output=True, text=True)
    res = []
    for line in r.stdout.splitlines():
        f = line.split("\t")
        if f and f[0] and "." in f[0]:
            res.append((f[0], f[1] if len(f) > 1 else f[0], f[2] if len(f) > 2 else ""))
    return res


def parse_progress(line, kind):
    """Map an output line of the helper (JSON) or flatpak (text) to an event dict or None."""
    if kind == "apt":
        import json
        try:
            return json.loads(line)
        except ValueError:
            return {"type": "log", "message": line}
    m = PCT_RE.search(line)
    if m:
        return {"type": "progress", "percent": float(m.group(1)), "text": line.strip()[:120]}
    return {"type": "log", "message": line}


def launch(variant):
    if variant["kind"] == "flatpak":
        subprocess.Popen(["flatpak", "run", variant["id"]], start_new_session=True)
        return True
    did = variant.get("desktop_id") or ""
    if did:
        for d in ("/usr/share/applications", "/usr/local/share/applications"):
            path = os.path.join(d, did)
            if os.path.exists(path):
                for opener in (["kioclient", "exec", path], ["gio", "launch", path], ["dex", path]):
                    if shutil.which(opener[0]):
                        subprocess.Popen(opener, start_new_session=True)
                        return True
    return False
