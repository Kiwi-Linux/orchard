"""Kiwi Orchard window: browse, install and update apps from Debian and Flathub."""
import argparse
import os
import sys
import threading
from collections import deque

from PySide6.QtCore import Property, QObject, QProcess, QSize, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPixmap
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider

from . import i18n, ops, safety
from .i18n import _
from .catalog import CATEGORIES, SOURCE_NAMES, Catalog
from .cli import CONFIG, prefer

HERE = os.path.dirname(os.path.abspath(__file__))

# Shown on the Explore page (first available source wins)
PICKS = ["org.mozilla.firefox", "org.libreoffice.LibreOffice", "org.kde.krita", "org.gimp.GIMP",
         "org.videolan.VLC", "com.obsproject.Studio", "org.inkscape.Inkscape", "org.blender.Blender",
         "com.valvesoftware.Steam", "com.spotify.Client", "org.telegram.desktop", "com.discordapp.Discord",
         "org.kde.kdenlive", "org.audacityteam.Audacity", "com.visualstudio.code", "org.thunderbird.Thunderbird"]


class ThemeIcons(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Pixmap)

    def requestPixmap(self, name, size, requested):
        px = requested.width() if requested.width() > 0 else 64
        icon = QIcon.fromTheme(name)
        if icon.isNull():
            icon = QIcon.fromTheme("application-x-executable")
        pm = icon.pixmap(QSize(px, px))
        if pm.isNull():                     # no icon theme at all: a plain tile
            pm = QPixmap(px, px)
            pm.fill(QColor("#5A8F29"))
        if size is not None:
            size.setWidth(pm.width())
            size.setHeight(pm.height())
        return pm


def icon_url(ref):
    if ref.startswith("theme:"):
        return "image://theme/" + ref[6:]
    if ref.startswith("/"):
        return QUrl.fromLocalFile(ref).toString()
    return ref


class Backend(QObject):
    loadedChanged = Signal()
    appsChanged = Signal()          # installed state changed somewhere
    queueChanged = Signal()
    updatesChanged = Signal()
    message = Signal(str)
    _catalogReady = Signal()
    _updatesReady = Signal("QVariantList", "QVariantList")
    safetyChanged = Signal()
    _bugsReady = Signal("QVariantList", str)
    _lastReady = Signal("QVariantMap")

    def __init__(self):
        super().__init__()
        self.cat = Catalog()
        self._loaded = False
        self._queue = deque()
        self._current = None
        self._proc = None
        self._progress = -1.0
        self._status = ""
        self._buf = b""
        self._error = ""
        self._updates_apt = []
        self._updates_fp = []
        self._checking = False
        self._bugs = []
        self._bug_state = ""            # "", "checking", "done", "error"
        self._last = {}
        self._catalogReady.connect(self._on_catalog)
        self._updatesReady.connect(self._on_updates)
        self._bugsReady.connect(self._on_bugs)
        self._lastReady.connect(self._on_last)

    # --- loading --------------------------------------------------------------
    @Slot()
    def load(self):
        threading.Thread(target=lambda: (self.cat.load(), self._catalogReady.emit()), daemon=True).start()

    def _on_catalog(self):
        self._loaded = True
        self.loadedChanged.emit()
        self.appsChanged.emit()
        self.checkUpdates(False)

    @Property(bool, notify=loadedChanged)
    def loaded(self):
        return self._loaded

    # --- lists for QML ----------------------------------------------------------
    def _slim(self, app):
        return {"key": app["key"], "name": app["name"], "summary": app["summary"],
                "icon": icon_url(app["icon"]), "sources": app["sources"], "installed": app["installed"],
                "busy": self._is_busy(app["key"])}

    @Property("QVariantList", constant=True)
    def categories(self):
        return [{"id": c[0], "name": _(c[1]), "icon": "image://theme/" + c[3]} for c in CATEGORIES]

    @Slot(result="QVariantList")
    def picks(self):
        res = []
        for k in PICKS:
            a = self.cat.get(k)
            if a:
                res.append(self._slim(a))
        return res

    @Slot(str, result="QVariantList")
    def search(self, text):
        return [self._slim(a) for a in self.cat.search(text, limit=120)]

    @Slot(str, result="QVariantList")
    def category(self, cid):
        return [self._slim(a) for a in self.cat.category(cid)]

    @Slot(result="QVariantList")
    def installed(self):
        return [self._slim(a) for a in self.cat.installed()]

    @Slot(str, result="QVariantMap")
    def app(self, key):
        a = self.cat.get(key)
        if not a:
            return {}
        d = self._slim(a)
        d["variants"] = [{
            "source": SOURCE_NAMES.get(v["kind"], v["origin"]), "kind": v["kind"],
            "ref": v["ref"] if v["kind"] == "apt" else v["id"], "version": v.get("version", ""),
            "installed": v["installed"], "description": v["description"], "developer": v["developer"],
            "license": v["license"], "homepage": v["homepage"], "screenshot": v["screenshot"],
            "icon": icon_url(v["icon"]), "launchable": bool(v.get("desktop_id")) or v["kind"] == "flatpak",
        } for v in a["variants"]]
        pref = prefer()
        d["preferred"] = next((i for i, v in enumerate(a["variants"]) if v["installed"]),
                              next((i for i, v in enumerate(a["variants"]) if v["kind"] == pref), 0))
        return d

    # --- settings ---------------------------------------------------------------
    @Property(str, notify=appsChanged)
    def preferredSource(self):
        return prefer()

    @Slot(str)
    def setPreferredSource(self, kind):
        os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
        with open(CONFIG, "w") as f:
            f.write(f"prefer={kind}\n")
        self.appsChanged.emit()

    @Property(bool, constant=True)
    def flatpakAvailable(self):
        return ops.has_flatpak()

    # --- transactions -----------------------------------------------------------
    def _is_busy(self, key):
        return any(t["key"] == key for t in self._queue) or (self._current or {}).get("key") == key

    @Property("QVariantList", notify=queueChanged)
    def queue(self):
        items = ([self._current] if self._current else []) + list(self._queue)
        return [{"key": t["key"], "title": t["title"]} for t in items]

    @Property(float, notify=queueChanged)
    def progress(self):
        return self._progress

    @Property(str, notify=queueChanged)
    def status(self):
        return self._status

    @Property(bool, notify=queueChanged)
    def working(self):
        return self._current is not None

    def _enqueue(self, key, title, cmd, kind, ok_msg=""):
        self._queue.append({"key": key, "title": title, "cmd": cmd, "kind": kind, "ok_msg": ok_msg})
        self.queueChanged.emit()
        self.appsChanged.emit()
        if self._current is None:
            self._next()

    @Slot(str, int)
    def install(self, key, idx):
        a = self.cat.get(key)
        v = a["variants"][idx]
        self._enqueue(key, _("Installing {app}").format(app=a["name"]), ops.command_for("install", v), v["kind"])

    @Slot(str, int)
    def remove(self, key, idx):
        a = self.cat.get(key)
        v = a["variants"][idx]
        self._enqueue(key, _("Removing {app}").format(app=a["name"]), ops.command_for("remove", v), v["kind"])

    @Slot(str, int)
    def launch(self, key, idx):
        a = self.cat.get(key)
        if not ops.launch(a["variants"][idx]):
            self.message.emit(_("Could not start {app}.").format(app=a["name"]))

    @Slot()
    def upgradeAll(self):
        if self._updates_apt:
            safety.record_update([u[0] for u in self._updates_apt])
            self._enqueue("", _("Updating Debian packages"), ops.apt_cmd("upgrade"), "apt")
        if self._updates_fp:
            self._enqueue("", _("Updating Flatpak apps"), ops.flatpak_cmd("upgrade"), "flatpak")

    def _next(self):
        if not self._queue:
            self._current = None
            self._progress = -1.0
            self._status = ""
            self.queueChanged.emit()
            self.cat.refresh_installed()
            self.appsChanged.emit()
            if not self._checking:
                self.checkUpdates(False)
            self.refreshLastChange()
            return
        t = self._current = self._queue.popleft()
        self._progress = -1.0
        self._status = t["title"]
        self._error = ""
        self._buf = b""
        self.queueChanged.emit()
        p = self._proc = QProcess(self)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        p.readyReadStandardOutput.connect(self._read)
        p.finished.connect(self._done)
        p.start(t["cmd"][0], t["cmd"][1:])

    def _read(self):
        self._buf += bytes(self._proc.readAllStandardOutput())
        # flatpak redraws progress with \r
        parts = self._buf.replace(b"\r", b"\n").split(b"\n")
        self._buf = parts.pop()
        for raw in parts:
            line = raw.decode(errors="replace").strip()
            if not line:
                continue
            ev = ops.parse_progress(line, self._current["kind"])
            if ev.get("type") == "progress":
                self._progress = ev["percent"] / 100.0
                self._status = f"{self._current['title']}: {ev.get('text', '')}".strip(": ")
                self.queueChanged.emit()
            elif ev.get("type") == "error":
                self._error = ev["message"]

    def _done(self, code, _status):
        t = self._current
        if code != 0:
            if code in (126, 127) and not self._error:
                self._error = _("permission was not granted")
            self.message.emit(_("{task} failed: {reason}").format(
                task=t["title"], reason=self._error or _("exit code {code}").format(code=code)))
        elif t.get("ok_msg"):
            self.message.emit(t["ok_msg"])
        self._proc.deleteLater()
        self._proc = None
        self._next()

    # --- updates ------------------------------------------------------------------
    @Property(int, notify=updatesChanged)
    def updateCount(self):
        return len(self._updates_apt) + len(self._updates_fp)

    @Property(bool, notify=updatesChanged)
    def checking(self):
        return self._checking

    @Property("QVariantList", notify=updatesChanged)
    def updates(self):
        res = [{"name": p, "detail": f"{old} → {new}", "source": "Debian"} for p, old, new in self._updates_apt]
        res += [{"name": n, "detail": ver, "source": "Flathub"} for _id, n, ver in self._updates_fp]
        return res

    @Slot(bool)
    def checkUpdates(self, refresh=True):
        """Look for updates; with refresh, download fresh package lists first (asks for a password)."""
        if refresh:
            self._enqueue("", _("Checking for updates"), ops.apt_cmd("refresh"), "apt")
            if ops.has_flatpak():
                self._enqueue("", _("Refreshing Flathub"), ops.flatpak_cmd("refresh"), "flatpak")
            return
        self._checking = True
        self.updatesChanged.emit()

        def work():
            self._updatesReady.emit([list(x) for x in ops.apt_upgradable()],
                                    [list(x) for x in ops.flatpak_upgradable()])
        threading.Thread(target=work, daemon=True).start()

    def _on_updates(self, apt, fp):
        self._updates_apt, self._updates_fp = apt, fp
        self._checking = False
        self.updatesChanged.emit()
        self._check_bugs()

    # --- update safety --------------------------------------------------------------
    def _check_bugs(self):
        """On Testing/Sid, look up release-critical bugs in the pending Debian updates."""
        updates = [tuple(x) for x in self._updates_apt]
        if not updates:
            self._bugs, self._bug_state = [], ""
            self.safetyChanged.emit()
            return
        self._bug_state = "checking"
        self.safetyChanged.emit()

        def work():
            if not safety.wants_bug_check():
                self._bugsReady.emit([], "")
                return
            try:
                self._bugsReady.emit(safety.rc_bugs(updates), "done")
            except Exception:
                self._bugsReady.emit([], "error")
        threading.Thread(target=work, daemon=True).start()

    def _on_bugs(self, bugs, state):
        self._bugs, self._bug_state = bugs, state
        self.safetyChanged.emit()

    @Property("QVariantList", notify=safetyChanged)
    def rcBugs(self):
        return self._bugs

    @Property(str, notify=safetyChanged)
    def bugCheck(self):
        return self._bug_state

    @Slot()
    def refreshLastChange(self):
        def work():
            last = safety.last_change() or {}
            if last:
                last["packages"] = safety.recorded_update(safety.snapshot_epoch(last["date"]))
            self._lastReady.emit(last)
        threading.Thread(target=work, daemon=True).start()

    def _on_last(self, last):
        self._last = last
        self.safetyChanged.emit()

    @Property("QVariantMap", notify=safetyChanged)
    def lastChange(self):
        """The newest apt snapshot pair: {pre, post, date, packages} or {}."""
        return self._last

    @Slot()
    def undoLastUpdate(self):
        if not self._last:
            return
        self._enqueue("", _("Undoing the last update"),
                      ops.apt_cmd("undo", [str(self._last["pre"]), str(self._last["post"])]), "apt",
                      ok_msg=_("The last update was undone. Restart your computer to finish."))

    @Slot(str)
    def openUrl(self, url):
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl(url))


def main():
    ap = argparse.ArgumentParser(prog="kiwi-orchard")
    ap.add_argument("--search", help="open with this search")
    ap.add_argument("--app", help="open this app's page")
    ap.add_argument("--updates", action="store_true", help="open the Updates page")
    a, qt_args = ap.parse_known_args()

    if not os.environ.get("QT_QUICK_CONTROLS_STYLE") and os.path.isdir(
            "/usr/lib/x86_64-linux-gnu/qt6/qml/org/kde/desktop"):
        os.environ["QT_QUICK_CONTROLS_STYLE"] = "org.kde.desktop"
    app = QGuiApplication([sys.argv[0]] + qt_args)
    app.setApplicationName("kiwi-orchard")
    app.setApplicationDisplayName("Kiwi Orchard")
    i18n.install(app, "kiwi-orchard", HERE)
    app.setDesktopFileName("org.kiwilinux.orchard")
    app.setWindowIcon(QIcon.fromTheme("kiwi-orchard", QIcon.fromTheme("system-software-install")))

    backend = Backend()
    engine = QQmlApplicationEngine()
    engine.addImageProvider("theme", ThemeIcons())
    ctx = engine.rootContext()
    ctx.setContextProperty("backend", backend)
    ctx.setContextProperty("startSearch", a.search or "")
    ctx.setContextProperty("startApp", a.app or "")
    ctx.setContextProperty("startUpdates", a.updates)
    engine.load(QUrl.fromLocalFile(os.path.join(HERE, "qml", "Main.qml")))
    if not engine.rootObjects():
        return 1
    backend.load()
    backend.refreshLastChange()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
