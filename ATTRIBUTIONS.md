# Gitmun Shell attributions

Gitmun Shell includes the shared `gitmun-shell-core` library, Linux launcher and
Explorer extension from this repository. See [LICENSE](LICENSE) for the project licence.
The following credits cover direct dependencies, including build dependencies and artwork.

## Artwork

- The [Gitmun project](https://github.com/cst8t/gitmun) supplies the application logo.
  The Linux parent menu uses a copy of `src-tauri/icons/32x32.png` named
  `linux/gitmun-shell.png`. Explorer reads the parent icon from Gitmun itself.
- Microsoft Corporation supplies [Fluent System Icons](https://github.com/microsoft/fluentui-system-icons/tree/acc9fdaa5aa29883ff9acf9b5c944c18d2eb7331)
  under the MIT licence reproduced below. The Explorer submenu uses the Regular
  versions of Folder Open, Window New, Arrow Download, Checkmark Circle, Arrow Upload,
  Add Circle, History, Cloud Arrow Down and Folder Add. Gitmun Shell recolours and
  rasterises the original SVGs into multi-resolution ICO files.
- Dolphin and Nautilus request icons from the user's desktop theme, such as
  [Breeze](https://invent.kde.org/frameworks/breeze-icons) by KDE or
  [Adwaita](https://gitlab.gnome.org/GNOME/adwaita-icon-theme) by GNOME.
  The theme artwork stays on the user's system.

## Direct Rust dependencies

Versions are pinned in `Cargo.lock`. Each link leads to the upstream project and its licence files.

| Crate | Project or authors | Use | Licence |
| --- | --- | --- | --- |
| [toml](https://github.com/toml-rs/toml) | toml-rs contributors | Launcher configuration | MIT OR Apache-2.0 |
| [serde_json](https://github.com/serde-rs/json) | Serde contributors | Installer records | MIT OR Apache-2.0 |
| [sha2](https://github.com/RustCrypto/hashes) | RustCrypto developers | File checksums | MIT OR Apache-2.0 |
| [tempfile](https://github.com/Stebalien/tempfile) | Steven Allen and contributors | Temporary files and directories | MIT OR Apache-2.0 |
| [rustix](https://github.com/bytecodealliance/rustix) | Dan Gohman, Jakub Konka and contributors | Linux filesystem operations | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| [windows](https://github.com/microsoft/windows-rs) | Microsoft and contributors | Windows Shell and COM bindings | MIT OR Apache-2.0 |
| [windows-core](https://github.com/microsoft/windows-rs) | Microsoft and contributors | Windows interface support | MIT OR Apache-2.0 |
| [embed-resource](https://github.com/nabijaczleweli/rust-embed-resource) | наб and contributors | Windows resource compilation at build time | MIT |

## Desktop and installer dependencies

- The Dolphin plugin uses [Qt 6 Core, GUI and Widgets](https://www.qt.io/product/qt6)
  from The Qt Company and contributors, and KDE's [KIO](https://invent.kde.org/frameworks/kio)
  and [KCoreAddons](https://invent.kde.org/frameworks/kcoreaddons) for [Dolphin](https://apps.kde.org/dolphin/).
- The [GNOME Files](https://apps.gnome.org/Nautilus/) extension uses
  [Nautilus Python](https://gitlab.gnome.org/GNOME/nautilus-python),
  [PyGObject](https://pygobject.gnome.org/) and GNOME's
  [GLib, GObject and GIO](https://gitlab.gnome.org/GNOME/glib).
  The Linux launcher uses [libnotify](https://gitlab.gnome.org/GNOME/libnotify)'s
  `notify-send` for desktop notifications.
- The Windows integration uses Microsoft Windows Explorer, the Windows SDK and COM.
  The installer generator adapts the [Tauri 2.12.4 bundler templates](https://github.com/tauri-apps/tauri/tree/tauri-cli-v2.12.4/crates/tauri-bundler/src/bundle/windows)
  from the Tauri Programme within The Commons Conservancy and contributors
  (MIT OR Apache-2.0) for [NSIS](https://nsis.sourceforge.io/) and
  [WiX](https://wixtoolset.org/). Gitmun uses [Git for Windows](https://gitforwindows.org/) for Git operations on Windows.
- Artwork regeneration uses [librsvg](https://gitlab.gnome.org/GNOME/librsvg)'s
  `rsvg-convert` from the GNOME project. Builds and installation scripts use
  [Rust and Cargo](https://www.rust-lang.org/), [CMake](https://cmake.org/),
  [Python](https://www.python.org/) and [PowerShell](https://github.com/PowerShell/PowerShell).

## Microsoft Fluent System Icons licence

    MIT License

    Copyright (c) 2020 Microsoft Corporation

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.
