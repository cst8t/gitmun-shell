Format: 3.0 (quilt)
Source: gitmun-shell
Binary: gitmun-shell-core, gitmun-shell-kde, gitmun-shell-gnome
Architecture: any
Version: 0.1.0-1
Maintainer: cst8t <cst8t@users.noreply.github.com>
Homepage: https://github.com/cst8t/gitmun-shell
Standards-Version: 4.7.0
Build-Depends: cargo (>= 1.89), cmake, debhelper-compat (= 13), g++ <!pkg.gitmun-shell.nokde>, libkf6coreaddons-dev <!pkg.gitmun-shell.nokde>, libkf6kio-dev <!pkg.gitmun-shell.nokde>, pkg-config, qt6-base-dev <!pkg.gitmun-shell.nokde>, rustc (>= 1.89)
DEBTRANSFORM-TAR: gitmun-shell-0.1.0.tar.xz
DEBTRANSFORM-FILES: vendor.tar.xz debian.gitmun-shell-core.install debian.gitmun-shell-kde.install debian.gitmun-shell-gnome.install
Package-List:
 gitmun-shell-core deb utils optional arch=any
 gitmun-shell-kde deb utils optional arch=any
 gitmun-shell-gnome deb utils optional arch=any
Files:
