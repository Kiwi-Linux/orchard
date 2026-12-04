DESTDIR ?=
PYDIR = $(DESTDIR)/usr/lib/python3/dist-packages/orchard
all:
	python3 -m py_compile orchard/*.py helper/orchard-helper
install:
	for po in po/*.po; do [ -e "$$po" ] || continue; lang=$$(basename $$po .po); \
		install -d $(DESTDIR)/usr/share/locale/$$lang/LC_MESSAGES; \
		msgfmt --check -o $(DESTDIR)/usr/share/locale/$$lang/LC_MESSAGES/kiwi-orchard.mo $$po; done
	install -d $(PYDIR)/qml
	install -m644 orchard/*.py $(PYDIR)/
	install -m644 orchard/qml/*.qml $(PYDIR)/qml/
	install -Dm755 bin/orchard $(DESTDIR)/usr/bin/orchard
	install -Dm755 bin/kiwi-orchard $(DESTDIR)/usr/bin/kiwi-orchard
	install -Dm755 helper/orchard-helper $(DESTDIR)/usr/libexec/kiwi-orchard/orchard-helper
	install -d $(DESTDIR)/usr/share/applications
	msgfmt --desktop --template data/org.kiwilinux.orchard.desktop -d po -o $(DESTDIR)/usr/share/applications/org.kiwilinux.orchard.desktop
	install -Dm644 data/org.kiwilinux.orchard.policy $(DESTDIR)/usr/share/polkit-1/actions/org.kiwilinux.orchard.policy
	install -Dm644 data/60kiwi-orchard-icons $(DESTDIR)/etc/apt/apt.conf.d/60kiwi-orchard-icons
	install -Dm644 data/kiwi-orchard.svg $(DESTDIR)/usr/share/icons/hicolor/scalable/apps/kiwi-orchard.svg
	install -Dm644 data/orchard.bash-completion $(DESTDIR)/usr/share/bash-completion/completions/orchard
clean:
	rm -rf orchard/__pycache__ helper/__pycache__
.PHONY: all install clean
