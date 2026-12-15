# Dolphin

The `gitmun-shell-kde` package installs a prebuilt plugin in the system
Qt 6 plugin directory. Restart Dolphin after installation or removal.
No Plasma environment script or development tools are needed. If the menu
is missing, check the plugin in Dolphin's context menu settings and reinstall
the matching core package. See [package instructions](../../README.md#linux).

## Standalone installation

Run `./linux/install.sh --kde` from the extracted release directory. The installer
builds the file-item action plugin against the local KDE libraries. Install CMake,
a C++17 compiler, Qt 6 Widgets and KF6 KIO and CoreAddons development files first.
Installation, removal and Dolphin actions require no Python.
For source checkouts, each installation configures CMake and incrementally
rebuilds the plugin in `target/kde`. Release archives use a temporary build directory.

Sign out and back in so Plasma loads the per-user Qt plugin path from
`plasma-workspace/env/gitmun-shell.sh`. No system plugin directory is changed.
Remove with `./linux/uninstall.sh --kde` and sign in again.

Check a folder and its background, a file, and multiple files. Files only offer
Add inside a working tree. Remote URLs and mixed working trees are excluded.
