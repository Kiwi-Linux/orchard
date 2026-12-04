"""Translations for Kiwi's Qt apps.

Each app has gettext catalogs in po/<lang>.po, compiled at build time to
/usr/share/locale/<lang>/LC_MESSAGES/<domain>.mo. The same catalog serves
Python code (_("...")) and QML (qsTr("...")) through a QTranslator.

This file is copied into every app by tools/i18n/kiwi-i18n sync: edit it there.
"""
import gettext
import os

from PySide6.QtCore import QTranslator

_catalog = gettext.NullTranslations()
_bridge = None


def _localedirs(here):
    # running from the source tree (build/locale), then the installed system
    return [os.path.join(here, "..", "build", "locale"), "/usr/share/locale"]


def load(domain, here, languages=None):
    """Load the catalog for the user's language (or the given list of languages)."""
    global _catalog
    for d in _localedirs(here):
        try:
            _catalog = gettext.translation(domain, d, languages=languages)
            return
        except OSError:
            continue
    _catalog = gettext.NullTranslations()


def _(text):
    """Translate a string; English if there is no translation."""
    return _catalog.gettext(text)


class _QtBridge(QTranslator):
    """Serves qsTr() in QML from the gettext catalog."""

    def translate(self, context, source, disambiguation=None, n=-1):
        if not source:
            return None
        text = _catalog.gettext(source)
        return text if text != source else None      # None: no translation, Qt keeps the source

    def isEmpty(self):
        return False


def install(app, domain, here, languages=None):
    """Load the catalog and make QML's qsTr() use it. Call before loading QML."""
    global _bridge
    load(domain, here, languages)
    if _bridge is None:
        _bridge = _QtBridge(app)
        app.installTranslator(_bridge)


def switch(engine, domain, here, language):
    """Change the language while running, e.g. when the user picks one."""
    load(domain, here, [language, language.split("_")[0]] if language else None)
    engine.retranslate()
