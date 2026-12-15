# GNOME Files

The `gitmun-shell-gnome` package installs the extension under
`/usr/share/nautilus-python/extensions` and requires the Nautilus 4 Python
bindings. Restart Files once transfers finish. If the menu is missing,
verify the bindings and matching core are installed and check for a duplicate
user extension. See [package instructions](../../README.md#linux).

## Standalone installation

Install Nautilus with the Nautilus 4 Python bindings (`nautilus-python` on Arch
or `python3-nautilus` on Ubuntu). Run `./linux/install.sh --gnome` from the
extracted release directory and restart Files after active transfers finish.

Verify that selecting a child folder targets the child, while its parent's background
targets the parent. The two contexts need distinct menu IDs. Remove with
`./linux/uninstall.sh --gnome` and restart Files.
