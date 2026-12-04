# Kiwi Orchard

The software manager of [Kiwi Linux](https://kiwi-linux.github.io): apps from Debian and
Flathub in one catalog.

- `kiwi-orchard`: the window (PySide6/QML). Explore by category, search, install, remove,
  update everything, and undo the last update.
- `orchard`: the same in a terminal (`orchard search`, `orchard install`, `orchard upgrade`,
  `orchard undo`).
- On Debian Testing and Sid, Orchard checks Debian's bug tracker for release-critical bugs
  in pending updates and warns before installing them.
- `orchard-helper` does the privileged work through polkit.

Undo uses the Btrfs snapshots snapper takes around every apt run (`snapper undochange`).
Translations: German, Spanish, French, Italian, Polish, Swedish, Brazilian Portuguese, Russian, Japanese (`po/`).

## Where it is developed

This repository is a mirror of [`packages/kiwi-orchard`](https://github.com/Kiwi-Linux/kiwi-linux/tree/main/packages/kiwi-orchard)
in [Kiwi-Linux/kiwi-linux](https://github.com/Kiwi-Linux/kiwi-linux), where Kiwi Linux is
built. Please open issues and pull requests there.

## Building

```
dpkg-buildpackage -b -us -uc
```

Packages are published in the Kiwi apt repository, <https://kiwi-linux.github.io/apt>.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
