"""One catalog of apps from Debian (apt) and Flatpak remotes, built on AppStream."""
import os
import re
import shutil
import subprocess

import gi

gi.require_version("AppStream", "1.0")
from gi.repository import AppStream  # noqa: E402

# Orchard's categories: (id, name, freedesktop categories, icon)
def N_(text):
    """Marks a string for translation; it is translated where it is shown."""
    return text


CATEGORIES = [
    ("internet", N_("Internet"), ["Network", "WebBrowser", "Email", "Chat", "InstantMessaging"], "applications-internet"),
    ("office", N_("Office"), ["Office"], "applications-office"),
    ("graphics", N_("Graphics & Photos"), ["Graphics", "Photography"], "applications-graphics"),
    ("multimedia", N_("Audio & Video"), ["AudioVideo", "Audio", "Video"], "applications-multimedia"),
    ("games", N_("Games"), ["Game"], "applications-games"),
    ("development", N_("Development"), ["Development", "IDE"], "applications-development"),
    ("education", N_("Education & Science"), ["Education", "Science"], "applications-education"),
    ("utilities", N_("Utilities"), ["Utility"], "applications-utilities"),
    ("system", N_("System"), ["System", "Settings"], "applications-system"),
]

SOURCE_NAMES = {"apt": "Debian", "flatpak": "Flathub"}
APP_KINDS = (AppStream.ComponentKind.DESKTOP_APP,)


def norm_id(cid):
    cid = cid.lower()
    return cid[:-8] if cid.endswith(".desktop") else cid


def _icon(c):
    """Best icon reference: a local file path, a theme name ('theme:'), or a URL."""
    stock = None
    remote = None
    for i in sorted(c.get_icons(), key=lambda i: -(i.get_width() or 0)):
        k = i.get_kind()
        if k in (AppStream.IconKind.CACHED, AppStream.IconKind.LOCAL) and i.get_filename() \
                and os.path.exists(i.get_filename()):
            return i.get_filename()
        if k == AppStream.IconKind.STOCK and not stock:
            stock = "theme:" + i.get_name()
        if k == AppStream.IconKind.REMOTE and not remote:
            remote = i.get_url()
    return stock or remote or "theme:application-x-executable"


def _screenshot(c):
    for s in c.get_screenshots_all():
        imgs = sorted(s.get_images(), key=lambda im: abs((im.get_width() or 0) - 800))
        if imgs:
            return imgs[0].get_url()
    return ""


def installed_debs():
    out = subprocess.run(["dpkg-query", "-W", "-f=${db:Status-Abbrev} ${Package} ${Version}\n"],
                         capture_output=True, text=True).stdout
    res = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0].startswith("ii"):
            res[parts[1].split(":")[0]] = parts[2]
    return res


def installed_flatpaks():
    """{app id: {"origin", "version", "installation"}}"""
    if not shutil.which("flatpak"):
        return {}
    out = subprocess.run(["flatpak", "list", "--app", "--columns=application,origin,version,installation"],
                         capture_output=True, text=True).stdout
    res = {}
    for line in out.splitlines():
        f = line.split("\t")
        if len(f) >= 4:
            res[f[0]] = {"origin": f[1], "version": f[2], "installation": f[3]}
    return res


class Catalog:
    def __init__(self):
        self.pool = AppStream.Pool()
        if shutil.which("flatpak"):
            self.pool.set_flags(self.pool.get_flags() | AppStream.PoolFlags.LOAD_FLATPAK)
        self.debs = {}
        self.flatpaks = {}
        self.apps = {}          # key -> {"name", ..., "variants": [variant, ...]}

    def load(self):
        try:
            self.pool.load()
        except Exception:  # broken metadata: keep whatever loaded
            pass
        self.refresh_installed()
        self.apps = {}
        for c in self.pool.get_components().as_array():
            if c.get_kind() not in APP_KINDS:
                continue
            v = self._variant(c)
            if not v:
                continue
            key = norm_id(c.get_id())
            app = self.apps.get(key)
            if app is None:
                app = self.apps[key] = {
                    "key": key, "name": c.get_name() or key, "summary": c.get_summary() or "",
                    "categories": list(c.get_categories()), "variants": []}
            if not any(x["kind"] == v["kind"] and x["ref"] == v["ref"] for x in app["variants"]):
                app["variants"].append(v)
        # Debian first, then Flathub
        for app in self.apps.values():
            app["variants"].sort(key=lambda x: (x["kind"] != "apt", x["origin"]))
            self._update_app(app)
        return self

    def refresh_installed(self):
        self.debs = installed_debs()
        self.flatpaks = installed_flatpaks()
        for app in self.apps.values():
            for v in app["variants"]:
                v["installed"] = self._is_installed(v)
            self._update_app(app)

    def _update_app(self, app):
        app["installed"] = any(v["installed"] for v in app["variants"])
        lead = next((v for v in app["variants"] if v["installed"]), app["variants"][0])
        app["icon"] = lead["icon"]
        app["sources"] = [SOURCE_NAMES.get(v["kind"], v["origin"]) for v in app["variants"]]

    def _is_installed(self, v):
        if v["kind"] == "apt":
            return v["ref"] in self.debs
        info = self.flatpaks.get(v["id"])
        if info:
            v["installation"] = info["installation"]
        return info is not None

    def _variant(self, c):
        bundle = c.get_bundle(AppStream.BundleKind.FLATPAK)
        if bundle:
            kind, ref = "flatpak", bundle.get_id()
            app_id = ref.split("/")[1] if ref.count("/") >= 3 else c.get_id()
        elif c.get_pkgname():
            kind, ref, app_id = "apt", c.get_pkgname(), c.get_id()
        else:
            return None
        dev = c.get_developer()
        launch = c.get_launchable(AppStream.LaunchableKind.DESKTOP_ID)
        v = {"kind": kind, "ref": ref, "id": app_id, "origin": c.get_origin() or "",
             "name": c.get_name() or app_id, "summary": c.get_summary() or "",
             "description": c.get_description() or "", "icon": _icon(c), "screenshot": _screenshot(c),
             "developer": dev.get_name() if dev and dev.get_name() else "",
             "license": c.get_project_license() or "",
             "homepage": c.get_url(AppStream.UrlKind.HOMEPAGE) or "",
             "desktop_id": launch.get_entries()[0] if launch and launch.get_entries() else "",
             "version": ""}
        rel = c.get_releases_plain()
        if rel is not None and rel.get_size():
            v["version"] = rel.index_safe(0).get_version() or ""
        v["installed"] = self._is_installed(v)
        return v

    # --- queries ----------------------------------------------------------------
    def search(self, text, limit=200):
        text = text.strip()
        if not text:
            return []
        keys, seen = [], set()
        for c in self.pool.search(text).as_array():
            k = norm_id(c.get_id())
            if k in self.apps and k not in seen:
                seen.add(k)
                keys.append(k)
        # exact name or package matches first
        low = text.lower()

        def rank(k):
            a = self.apps[k]
            exact = a["name"].lower() == low or any(v["ref"] == low or v["id"].lower() == low for v in a["variants"])
            return (not exact, not a["name"].lower().startswith(low))
        keys.sort(key=rank)
        return [self.apps[k] for k in keys[:limit]]

    def category(self, cat_id):
        cats = next((c[2] for c in CATEGORIES if c[0] == cat_id), [])
        res = [a for a in self.apps.values() if any(c in cats for c in a["categories"])]
        return sorted(res, key=lambda a: a["name"].lower())

    def installed(self):
        return sorted((a for a in self.apps.values() if a["installed"]), key=lambda a: a["name"].lower())

    def get(self, key):
        return self.apps.get(norm_id(key))

    def resolve(self, name, prefer=None, plain_debs=True):
        """Find what to install for a user-supplied name.

        'apt:pkg' and 'flatpak:id' pick the source. Otherwise an app id or exact name
        is looked up in the catalog, then a plain Debian package of that name.
        Returns a variant dict or None. plain_debs=False skips that last step, which
        runs apt-cache (slow: keep it off the GUI thread).
        """
        kind = None
        if ":" in name and name.split(":", 1)[0] in ("apt", "deb", "flatpak", "flathub"):
            kind, name = name.split(":", 1)
            kind = "apt" if kind in ("apt", "deb") else "flatpak"
        app = self.get(name) or next((a for a in self.apps.values() if a["name"].lower() == name.lower()), None)
        if app is None:
            app = next((a for a in self.apps.values() if any(v["ref"] == name or v["id"] == name
                                                             for v in a["variants"])), None)
        if app:
            vs = [v for v in app["variants"] if not kind or v["kind"] == kind]
            if prefer and not kind:
                vs.sort(key=lambda v: v["kind"] != prefer)
            if vs:
                return vs[0]
        if plain_debs and kind in (None, "apt") and deb_exists(name):
            return {"kind": "apt", "ref": name, "id": name, "name": name, "origin": "debian",
                    "installed": name in self.debs, "summary": ""}
        return None


PKG_RE = re.compile(r"^[a-z0-9][a-z0-9+.\-]*(:[a-z0-9]+)?$")


def deb_exists(name):
    if not PKG_RE.match(name):
        return False
    r = subprocess.run(["apt-cache", "show", "--no-all-versions", name], capture_output=True, text=True)
    return r.returncode == 0 and bool(r.stdout.strip())


def apt_search(text):
    """Plain Debian packages (not just apps), for the command line."""
    out = subprocess.run(["apt-cache", "search", "--", text], capture_output=True, text=True).stdout
    res = []
    for line in out.splitlines():
        name, _, summary = line.partition(" - ")
        res.append((name, summary))
    return res
