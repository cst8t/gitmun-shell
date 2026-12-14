# Gitmun Shell

Optional file manager actions for Gitmun. Requires a Gitmun build whose
`gitmun --help` lists update, commit, push, add and log.
The integrations support local files and folders in Explorer, Dolphin and GNOME Files.

| Action | Result |
| --- | --- |
| Open Repository in Gitmun | Reuse a recent window or launch Gitmun |
| Open Repository in New Window | Open a separate window |
| Update… | Confirm, fetch and pull the current branch |
| Commit… | Open Changes without committing |
| Push… | Confirm and push without forcing |
| Add | Immediately stage selected paths and display Changes |
| Show Commit Log | Open the repository history |
| Clone Repository Here… | Suggest an editable child directory when the URL is entered |
| Initialise Repository Here | Immediately initialise the selected directory and open it |

Update through Show Commit Log require a working tree. Selecting a file or
multiple items offers only Add, and only within one working tree. Background
Add covers the displayed directory, including changes and deletions below it.

## Linux

Extract the Linux x86-64 release archive. The Rust launcher handles installation
and removal. Only the Nautilus adapter requires Python at runtime. For a source
checkout, first run `cargo build --locked --release -p gitmun-shell-launcher -p gitmun-shell-core`.

```sh
./linux/install.sh                         # detect the current desktop
./linux/install.sh --kde
./linux/install.sh --gnome
./linux/install.sh --all --gitmun "/path/to/Gitmun.AppImage"
./linux/uninstall.sh --kde
./linux/uninstall.sh --gnome
./linux/uninstall.sh --all
```

See [Dolphin](linux/kde/README.md) and [Nautilus](linux/gnome/README.md)
for dependencies. The shared executable lives in `~/.local/bin`. No administrator
rights, application desktop overrides or background service are needed.
Use native Gitmun or an executable AppImage. Flatpak is outside this release.

The launcher checks `GITMUN_EXE`, then `$XDG_CONFIG_HOME/gitmun-shell/config.toml`
(default `~/.config/gitmun-shell/config.toml`), then `gitmun` on PATH. An explicit
invalid target stops the launch. If an AppImage moves, update the absolute path.

```toml
[gitmun]
executable = "/home/me/Applications/Gitmun.AppImage"
```

Run `~/.local/bin/gitmun-shell-core open "$PWD"` to diagnose launch problems.
The installer records checksums in `$XDG_DATA_HOME/gitmun-shell/installed.json`
(default data directory `~/.local/share`). It preserves modified files on removal.
Removing the last adapter also removes the unmodified launcher and generated config.

## Windows

MSIX registers the native Explorer DLL with Windows. NSIS and MSI offer a checked
option for classic menus under **Show more options** on Windows 11. For unattended
installation use `/NoShellIntegration` with NSIS or `GITMUN_SHELL=0` with MSI.
Pass the matching argument through WinGet for the chosen installer.

For a standalone executable run the following from the scripts directory.
Use the unregister script before switching
from a manual registration to an installer-managed one.

```powershell
# Place gitmun_explorer.dll beside gitmun.exe first.
./register-context-menu.ps1 -GitmunExe 'C:\Program Files\Gitmun\gitmun.exe'
./unregister-context-menu.ps1
```

## Development and releases

```sh
cargo fmt --all --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace
cargo build --locked --release -p gitmun-shell-launcher -p gitmun-shell-core
cmake -S linux/kde -B target/kde
cmake --build target/kde --target gitmunmenu menu-check
python3 -m unittest discover -s tests -v
python3 windows/prepare.py target/shell --dll target/release/gitmun_explorer.dll
```

The Rust core defines the ordered actions for each selection. Explorer uses
these rules directly. Dolphin and Nautilus call `gitmun_menu_actions` in
`~/.local/lib/gitmun-shell/libgitmun_shell_core.so` and translate the labels
locally. Both hide the menu if the library or entry point is unavailable.
Reinstall the adapters and restart the file managers after changing the menu.

Build `gitmun-explorer` on x64 Windows. The installer generator checks both Tauri
2.12.4 template hashes before applying the menu changes. Pass `--templates DIR`
to use local copies of installer.nsi and main.wxs. Recheck both templates when
upgrading Tauri. Test install, silent opt-out, repair, upgrade and removal on Windows.

A v-prefixed release tag builds the Linux launcher archive, Windows DLL and manual
scripts, source archive and SHA-256 checksums. Release assets inherit repository
visibility. Pin the published revision in Gitmun after testing the matching CLI.

Future packages can separate gitmun-shell-core, gitmun-shell-kde and gitmun-shell-gnome.
Nemo, Thunar, Caja and PCManFM-Qt can call the same executable. Clipboard cloning, properties and status emblems are future work. Assess
the latency and caching requirements of emblems separately.
