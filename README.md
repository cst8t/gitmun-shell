# Gitmun Shell

Gitmun Shell adds [Gitmun](https://github.com/cst8t/gitmun) actions to the
right-click menu in Windows File Explorer, KDE Dolphin and GNOME Files
(Nautilus). You can stage selected files, review changes or open a repository's
history from the folder you're working in.

Gitmun Shell is optional. Your file manager shows the actions available for
the selection, and Gitmun handles the Git operations and confirmation prompts.

## Installation

Install Gitmun first. Run `gitmun --help` and check for `update`, `commit`,
`push`, `add` and `log`. For cloning into a folder, `gitmun clone --help`
must also list `--parent`. Gitmun 0.15.1 lacks these actions. Use a build
that passes both checks before enabling the integration.

### Windows

If you installed Gitmun with MSIX, Windows registers the Explorer extension
automatically. The NSIS and MSI installers offer a preselected option for
classic context menus. On Windows 11, look under **Show more options** for
these menus.

For unattended installs, use `/NoShellIntegration` with NSIS or
`GITMUN_SHELL=0` with MSI to opt out. With WinGet, pass the argument that
matches the installer.

For a standalone copy of Gitmun, extract the Windows x86-64 ZIP from
[Releases](https://github.com/cst8t/gitmun-shell/releases). Copy
`gitmun_explorer.dll` beside `gitmun.exe`, then open PowerShell in the
extracted `scripts` directory and supply the actual path to Gitmun.

```powershell
./register-context-menu.ps1 -GitmunExe 'C:\Program Files\Gitmun\gitmun.exe'
```

To remove the manual registration, run `./unregister-context-menu.ps1` from
the same directory. Do this before switching to an installer-managed copy.

### Linux

Use a native Gitmun executable or an executable AppImage. Flatpak is
unsupported. Choose one installation method per file manager to avoid
duplicate menus.

#### Packages from Open Build Service

With the [Gitmun repository](https://build.opensuse.org/package/show/home:cst8t:gitmun/gitmun-shell)
configured for your distribution, install the adapter for your file manager.

| Distribution | Dolphin | GNOME Files |
| --- | --- | --- |
| Debian or Ubuntu | `sudo apt install gitmun-shell-kde` | `sudo apt install gitmun-shell-gnome` |
| Fedora | `sudo dnf install gitmun-shell-kde` | `sudo dnf install gitmun-shell-gnome` |
| openSUSE | `sudo zypper install gitmun-shell-kde` | `sudo zypper install gitmun-shell-gnome` |

Leap 15.6 supports GNOME Files only. Both adapters require the matching
`gitmun-shell-core` package. Gitmun itself is suggested, so you can use
an AppImage. Restart the file manager after installing or removing an adapter.

#### Standalone archive

Extract the Linux x86-64 archive from
[Releases](https://github.com/cst8t/gitmun-shell/releases) and open a terminal
in the extracted `gitmun-shell` directory. The installer runs as your user
and places the shared launcher in `~/.local/bin`. No background service is
required.

| File manager | Install these dependencies first | Run | Finish setup |
| --- | --- | --- | --- |
| [Dolphin](linux/kde/README.md) | CMake, a C++17 compiler, Qt 6 Widgets and KF6 KIO and CoreAddons development files | `./linux/install.sh --kde` | Sign out and back in |
| [GNOME Files](linux/gnome/README.md) | Nautilus 4 Python bindings, such as `python3-nautilus` on Ubuntu | `./linux/install.sh --gnome` | Restart Files after transfers finish |

Run `./linux/install.sh` without arguments to detect the current desktop.
To install both integrations and specify an AppImage, run the following
with your own absolute path.

```sh
./linux/install.sh --all --gitmun "/home/me/Applications/Gitmun.AppImage"
```

If you're installing from a source checkout, build the launcher and library
from the repository root before running the installer.

```sh
cargo build --locked --release -p gitmun-shell-launcher -p gitmun-shell-core
```

#### Installing local Debian and Fedora packages

Extract the matching x86-64 artefacts from
the [build workflow](https://github.com/cst8t/gitmun-shell/actions/workflows/build.yml)
into an empty directory. Each file manager package requires the exact same
version of `gitmun-shell-core`. Install Gitmun separately.

For Dolphin on Debian, run the following in that directory.

```sh
sudo apt install ./gitmun-shell-core_*.deb ./gitmun-shell-kde_*.deb
```

For Dolphin on Fedora, use this command.

```sh
sudo dnf install ./gitmun-shell-core-*.rpm ./gitmun-shell-kde-*.rpm
```

For Files, replace `kde` with `gnome`. You can also install both packages
alongside the core. Restart the affected file managers after installation
or removal. See the [packaging guide](packaging/README.md) for local builds.

#### Choosing the Gitmun executable

The Linux launcher checks these locations in order.

1. The `GITMUN_EXE` environment variable.
2. `$XDG_CONFIG_HOME/gitmun-shell/config.toml`, which defaults to
   `~/.config/gitmun-shell/config.toml`.
3. `gitmun` on your `PATH`.

An invalid explicit path stops the launch. If you move your AppImage,
update the path in your configuration file.

```toml
[gitmun]
executable = "/home/me/Applications/Gitmun.AppImage"
```

#### Removing or switching Linux installations

Before switching methods, save your AppImage configuration and remove the
old integration using the method you used to install it. Restore the saved
configuration if the uninstaller removed it.

- **Standalone** – Run `./linux/uninstall.sh --kde`, `--gnome` or `--all`
  from the extracted directory. Sign out and back in after removing the
  Plasma integration. Restart Files after removing its extension.
- **Packages** – Run `sudo apt remove gitmun-shell-kde` or
  `sudo dnf remove gitmun-shell-kde`. Substitute `gnome` for Files.
  Remove `gitmun-shell-core` after the last integration if you no longer
  need it. Package removal preserves your configuration.

The standalone installer records checksums in
`$XDG_DATA_HOME/gitmun-shell/installed.json` (by default,
`~/.local/share/gitmun-shell/installed.json`). It preserves modified files.
Removing the last integration also removes the launcher and generated
configuration if they are unchanged.

## Usage

Right-click a local folder to act on that folder. Right-click empty space
inside a folder to act on the directory currently displayed.

For example, to stage two changed files, select both in the same working
tree, right-click and choose **Add**. Gitmun stages them immediately and
opens Changes so you can review them before committing.

**Add on the folder background stages changes throughout that directory,
including deletions and changes in subdirectories.** Selecting a file or
multiple items offers only **Add**, and all items must belong to one working
tree.

| Action | What happens |
| --- | --- |
| Open Repository in Gitmun | Reuses a recent Gitmun window or launches Gitmun. |
| Open Repository in New Window | Opens the repository in a separate window. |
| Update | Fetches and fast-forwards the current branch. Diverged branches require review in Gitmun. |
| Commit… | Opens a standalone Changes window for staging, reverting and committing. |
| Push | Pushes immediately to the tracked upstream without forcing. |
| Add | Stages the selected paths without opening a project. |
| Show Commit Log | Opens the repository history. |
| Clone Repository Here… | Suggests a subdirectory when you enter the repository URL. You can edit the destination. |
| Initialise Repository Here | Immediately creates a repository in the selected directory and opens it. |

**Update**, **Commit…**, **Push**, **Add** and **Show Commit Log** require
a working tree.

## Support

If the Linux menu is missing, restart the file manager and check that the
launcher and core library come from the same installation. Check the
[Dolphin plugin settings](linux/kde/README.md) or the
[Files Python bindings](linux/gnome/README.md).

If the menu appears but Gitmun fails to open, run the appropriate command
from inside a repository to test the launcher directly.

```sh
# Standalone
~/.local/bin/gitmun-shell-core open "$PWD"

# Debian or Fedora package
/usr/bin/gitmun-shell-core open "$PWD"
```

[Report an issue](https://github.com/cst8t/gitmun-shell/issues) with your
operating system, file manager, Gitmun version, installation method and
the steps to reproduce the problem. Include whether you clicked a folder,
its background or a selection of files.

## Roadmap

Possible additions include clipboard cloning, repository properties and
status emblems. Nemo, Thunar, Caja and PCManFM-Qt could reuse the Linux
launcher. Status emblems need a separate assessment of latency and caching.

## Contributing

The [Rust core](core/) decides which actions to show and in what order.
Explorer uses it directly. Dolphin and Files call `gitmun_menu_actions` in
`libgitmun_shell_core.so` and translate labels locally. Both hide the menu
if the library or entry point is unavailable.

Run the workspace checks from the repository root.

```sh
cargo fmt --all --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace
```

On Linux, build the launcher and library as described under
[Standalone archive](#standalone-archive), then run the desktop checks.

```sh
cmake -S linux/kde -B target/kde
cmake --build target/kde --target gitmunmenu menu-check
python3 -m unittest discover -s tests -v
```

On x64 Windows, build the Explorer extension and prepare the installer files.

```powershell
cargo build --locked --release -p gitmun-explorer
python3 windows/prepare.py target/shell --dll target/release/gitmun_explorer.dll
```

The Explorer DLL embeds the action icons and their licence. To regenerate the
checked-in ICO files after changing the SVG artwork or colours, run
`python3 windows/explorer/icons/generate.py` with `rsvg-convert` (librsvg 2.63.4)
on your path. Ordinary builds use the existing ICO files.

The generator verifies both Tauri 2.12.4 template hashes before applying
menu changes. Use `--templates DIR` for local copies of `installer.nsi` and
`main.wxs`. Recheck both templates when upgrading Tauri.

After menu changes, reinstall the affected integrations and restart the
file managers. Test folder selections and backgrounds with Gitmun closed
and open. For Windows installer changes, check installation, silent opt-out,
repair, upgrade and removal on Windows 10 and 11.

### Releases

A tag beginning with `v` builds the Linux archive, Windows DLL and registration
scripts, source archive and SHA-256 checksums. Release assets inherit the
repository's visibility. Test the matching Gitmun CLI before pinning the
full published commit in Gitmun.

## Licence

Gitmun Shell is licensed under the [GNU General Public License version 3](LICENSE).
See [Attributions](ATTRIBUTIONS.md) for artwork and direct dependencies.
