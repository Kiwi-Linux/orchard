"""orchard: install and update software from Debian and Flathub.

  orchard search TEXT            find apps (and, with --all, every Debian package)
  orchard install NAME...        install apps; NAME may be an app id, a name,
                                 a Debian package, apt:PKG or flatpak:APP.ID
  orchard remove NAME...         remove apps
  orchard update                 refresh package lists and show available updates
  orchard upgrade                install all updates (Debian and Flatpak); on Testing
                                 and Sid, warns about serious bugs in them first
  orchard undo                   undo the last Debian package update (Btrfs snapshots)
  orchard list                   installed apps
  orchard info NAME              details about an app
  orchard gui                    open the Orchard window
"""
import argparse
import os
import subprocess
import sys
import textwrap

from . import ops, safety
from .catalog import SOURCE_NAMES, Catalog, apt_search

BOLD = "\033[1m" if sys.stdout.isatty() else ""
DIM = "\033[2m" if sys.stdout.isatty() else ""
GREEN = "\033[32m" if sys.stdout.isatty() else ""
RESET = "\033[0m" if sys.stdout.isatty() else ""
CONFIG = os.path.expanduser("~/.config/kiwi-orchard.conf")


def prefer():
    """Preferred source when an app exists in both: 'apt' (default) or 'flatpak'."""
    try:
        with open(CONFIG) as f:
            for line in f:
                if line.startswith("prefer="):
                    v = line.split("=", 1)[1].strip()
                    return v if v in ("apt", "flatpak") else "apt"
    except OSError:
        pass
    return "apt"


def run(cmd):
    """Run a command attached to the terminal; return its exit code."""
    return subprocess.call(cmd)


def badge(v):
    return SOURCE_NAMES.get(v["kind"], v["origin"])


def cmd_search(a, cat):
    apps = cat.search(" ".join(a.text))
    for app in apps[:a.limit]:
        mark = f"{GREEN}●{RESET}" if app["installed"] else " "
        print(f"{mark} {BOLD}{app['name']}{RESET} {DIM}({', '.join(app['sources'])}){RESET}")
        print(f"    {app['summary']}")
        print(f"    {DIM}orchard install {app['variants'][0]['id'].removesuffix('.desktop')}{RESET}")
    if a.all:
        shown = {v["ref"] for app in apps for v in app["variants"] if v["kind"] == "apt"}
        pk = [(n, s) for n, s in apt_search(" ".join(a.text)) if n not in shown]
        if pk:
            print(f"\n{BOLD}Other Debian packages{RESET}")
            for n, s in pk[:a.limit]:
                mark = f"{GREEN}●{RESET}" if n in cat.debs else " "
                print(f"{mark} {n} {DIM}- {s}{RESET}")
    if not apps and not a.all:
        print("No apps found. Try --all to search every Debian package.")
    return 0


def _resolve_all(names, cat, want_installed):
    todo = []
    for n in names:
        v = cat.resolve(n, prefer=prefer())
        if v is None:
            print(f"orchard: nothing called '{n}' found", file=sys.stderr)
            return None
        if want_installed is not None and v["installed"] != want_installed:
            # for remove: pick the installed variant if another one matched first
            app = cat.get(n)
            alt = next((x for x in (app["variants"] if app else []) if x["installed"] == want_installed), None)
            if alt is None:
                print(f"{v['name']} is {'not ' if want_installed else 'already '}installed.")
                continue
            v = alt
        todo.append(v)
    return todo


def _apply(action, todo):
    debs = [v["ref"] for v in todo if v["kind"] == "apt"]
    fps = [v for v in todo if v["kind"] == "flatpak"]
    for v in todo:
        print(f"{'Installing' if action == 'install' else 'Removing'} {BOLD}{v['name']}{RESET} from {badge(v)}",
              flush=True)
    rc = 0
    if debs:
        rc |= run(ops.apt_cmd(action, debs, json=False))
    for v in fps:
        rc |= run(ops.command_for(action, v))
    return 1 if rc else 0


def cmd_install(a, cat):
    if a.flatpak:
        names = ["flatpak:" + n for n in a.names]
    elif a.apt:
        names = ["apt:" + n for n in a.names]
    else:
        names = a.names
    todo = _resolve_all(names, cat, want_installed=False)
    if todo is None:
        return 1
    return _apply("install", todo) if todo else 0


def cmd_remove(a, cat):
    todo = _resolve_all(a.names, cat, want_installed=True)
    if todo is None:
        return 1
    return _apply("remove", todo) if todo else 0


def cmd_update(a, cat):
    rc = run(ops.apt_cmd("refresh", json=False))
    if ops.has_flatpak():
        run(ops.flatpak_cmd("refresh"))
    debs = ops.apt_upgradable()
    fps = ops.flatpak_upgradable()
    if not debs and not fps:
        print("Everything is up to date.")
        return rc
    if debs:
        print(f"\n{BOLD}{len(debs)} Debian package updates{RESET}")
        for p, old, new in debs[:40]:
            print(f"  {p} {DIM}{old} → {new}{RESET}")
        if len(debs) > 40:
            print(f"  … and {len(debs) - 40} more")
    if fps:
        print(f"\n{BOLD}{len(fps)} Flatpak updates{RESET}")
        for i, n, ver in fps:
            print(f"  {n} {DIM}{ver}{RESET}")
    print("\nRun 'orchard upgrade' to install them.")
    return rc


def warn_bugs(debs):
    """Print release-critical bugs in pending updates (Testing/Sid). Returns how many."""
    if not debs or not safety.wants_bug_check():
        return 0
    print(f"{DIM}Checking Debian's bug tracker for serious bugs in {len(debs)} updates…{RESET}", flush=True)
    try:
        bugs = safety.rc_bugs(debs)
    except Exception as e:
        print(f"{DIM}Could not check: {e}{RESET}")
        return 0
    if bugs:
        print(f"\n{BOLD}{len(bugs)} serious bugs are reported against these updates:{RESET}")
        for b in bugs[:20]:
            print(f"  {b['package']} {DIM}{b['version']}{RESET}  #{b['bug']} ({b['severity']}) {b['title']}")
            print(f"    {DIM}{b['url']}{RESET}")
        if len(bugs) > 20:
            print(f"  … and {len(bugs) - 20} more")
    return len(bugs)


def ask(question):
    if not sys.stdin.isatty():
        return True
    try:
        return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


def cmd_upgrade(a, cat):
    rc = 0
    if not a.flatpak:
        debs = ops.apt_upgradable()
        if warn_bugs(debs) and not a.yes and not ask("\nUpdate anyway? You can undo it with 'orchard undo'."):
            return 1
        if debs:
            safety.record_update([p for p, _, _ in debs])
        rc |= run(ops.apt_cmd("upgrade", json=False))
    if not a.apt and ops.has_flatpak():
        rc |= run(ops.flatpak_cmd("upgrade"))
    return 1 if rc else 0


def cmd_undo(a, cat):
    last = safety.last_change()
    if not last:
        print("Nothing to undo: the last update was already undone, or this system has no apt snapshots\n"
              "(snapshots need a Btrfs system with snapper).")
        return 1
    pkgs = safety.recorded_update(safety.snapshot_epoch(last["date"]))
    print(f"Last software change: {last['date'][:16]} (snapshots {last['pre']} → {last['post']})")
    if pkgs:
        print(f"  {len(pkgs)} packages: " + ", ".join(pkgs[:12]) + (", …" if len(pkgs) > 12 else ""))
    print("System files go back to how they were before it; your home folder is not touched,\n"
          "and the current state is saved as a snapshot first.")
    if not a.yes and not ask("Undo it?"):
        return 1
    rc = run(ops.apt_cmd("undo", [str(last["pre"]), str(last["post"])], json=False))
    if rc == 0:
        print(f"{GREEN}Done.{RESET} Restart your computer to finish.")
    return rc


def cmd_list(a, cat):
    for app in cat.installed():
        for v in app["variants"]:
            if v["installed"]:
                print(f"{app['name']:<34} {DIM}{badge(v):<8} {v['ref'] if v['kind'] == 'apt' else v['id']}{RESET}")
    return 0


def cmd_info(a, cat):
    app = cat.get(a.name) or next(iter(cat.search(a.name)), None)
    if not app:
        print(f"orchard: nothing called '{a.name}' found", file=sys.stderr)
        return 1
    print(f"{BOLD}{app['name']}{RESET} — {app['summary']}")
    for v in app["variants"]:
        state = f"{GREEN}installed{RESET}" if v["installed"] else "available"
        ref = v["ref"] if v["kind"] == "apt" else v["id"]
        print(f"  {badge(v):<8} {ref:<40} {v.get('version') or ''} {state}")
    lead = app["variants"][0]
    for k in ("developer", "license", "homepage"):
        if lead.get(k):
            print(f"  {k.capitalize() + ':':<10} {lead[k]}")
    if lead.get("description"):
        import html
        import re
        text = re.sub(r"<li>", "\n • ", lead["description"])
        text = re.sub(r"</p>", "\n\n", text)
        text = html.unescape(re.sub(r"<[^>]+>", "", text)).strip()
        print()
        for para in text.split("\n"):
            print(textwrap.fill(para, 88, initial_indent="  ", subsequent_indent="    ") if para.strip() else "")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="orchard", description="Kiwi Orchard: apps from Debian and Flathub",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("search", aliases=["s"])
    p.add_argument("text", nargs="+")
    p.add_argument("--all", "-a", action="store_true", help="also list Debian packages that are not apps")
    p.add_argument("--limit", type=int, default=25)
    for name, al in (("install", ["i", "add"]), ("remove", ["rm", "uninstall"])):
        p = sub.add_parser(name, aliases=al)
        p.add_argument("names", nargs="+")
        if name == "install":
            g = p.add_mutually_exclusive_group()
            g.add_argument("--apt", "--debian", action="store_true", help="install from Debian")
            g.add_argument("--flatpak", "--flathub", action="store_true", help="install from Flathub")
    sub.add_parser("update", aliases=["refresh"])
    p = sub.add_parser("upgrade", aliases=["up"])
    g = p.add_mutually_exclusive_group()
    g.add_argument("--apt", action="store_true", help="only Debian packages")
    g.add_argument("--flatpak", action="store_true", help="only Flatpak apps")
    p.add_argument("--yes", "-y", action="store_true", help="don't ask, even if serious bugs are reported")
    p = sub.add_parser("undo")
    p.add_argument("--yes", "-y", action="store_true", help="don't ask for confirmation")
    sub.add_parser("list", aliases=["ls"])
    p = sub.add_parser("info", aliases=["show"])
    p.add_argument("name")
    sub.add_parser("gui")
    a = ap.parse_args(argv)

    if a.cmd is None:
        ap.print_help()
        return 0
    if a.cmd == "gui":
        os.execvp("kiwi-orchard", ["kiwi-orchard"])
    fn = {"search": cmd_search, "s": cmd_search, "install": cmd_install, "i": cmd_install, "add": cmd_install,
          "remove": cmd_remove, "rm": cmd_remove, "uninstall": cmd_remove, "update": cmd_update,
          "refresh": cmd_update, "upgrade": cmd_upgrade, "up": cmd_upgrade, "list": cmd_list, "ls": cmd_list,
          "info": cmd_info, "show": cmd_info, "undo": cmd_undo}[a.cmd]
    cat = Catalog()
    if fn not in (cmd_update, cmd_upgrade, cmd_undo):
        cat.load()
    try:
        return fn(a, cat)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
