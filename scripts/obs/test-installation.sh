#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 2 && $# != 3 ]]; then
    echo "Usage: $0 <debian|fedora> <binary-directory> [previous-binary-directory]" >&2
    exit 2
fi
case "$1" in
    debian) image=debian:trixie ;;
    fedora) image=fedora:44 ;;
    *) exit 2 ;;
esac
previous=()
if [[ $# == 3 ]]; then
    previous=(-v "$(realpath "$3"):/previous:ro")
fi
docker run --rm -i "${previous[@]}" -v "$(realpath "$2"):/packages:ro" "$image" bash -seu -- "$1" <<'CHECK'
cd /packages
if [[ $1 == debian ]]; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update
    install=(apt-get install -y --no-install-recommends)
    remove=(dpkg --remove)
    core=(./gitmun-shell-core_*.deb)
    kde=(./gitmun-shell-kde_*.deb)
    gnome=(./gitmun-shell-gnome_*.deb)
    libdir=/usr/lib/x86_64-linux-gnu
else
    install=(dnf install -y --setopt=install_weak_deps=False)
    remove=(rpm -e)
    core=(./gitmun-shell-core-[0-9]*.rpm)
    kde=(./gitmun-shell-kde-[0-9]*.rpm)
    gnome=(./gitmun-shell-gnome-[0-9]*.rpm)
    libdir=/usr/lib64
fi
plugin=$libdir/qt6/plugins/kf6/kfileitemaction/gitmunmenu.so
extension=/usr/share/nautilus-python/extensions/gitmun.py
mkdir -p ~/.config/gitmun-shell ~/.local/bin
echo original > ~/.config/gitmun-shell/config.toml
echo original > ~/.local/bin/gitmun-shell-core
if [[ -d /previous ]]; then
    if [[ $1 == debian ]]; then
        "${install[@]}" /previous/gitmun-shell-{core,gnome}_*.deb
        if command -v dolphin; then exit 1; fi
        "${install[@]}" /previous/gitmun-shell-kde_*.deb
        "${install[@]}" "${core[@]}" "${kde[@]}" "${gnome[@]}"
        expected=$(dpkg-deb -f "${core[0]}" Version)
        for component in core kde gnome; do
            test "$(dpkg-query -W -f='${Version}' gitmun-shell-$component)" = "$expected"
        done
    else
        "${install[@]}" /previous/gitmun-shell-{core,gnome}-[0-9]*.rpm
        if command -v dolphin; then exit 1; fi
        "${install[@]}" /previous/gitmun-shell-kde-[0-9]*.rpm
        dnf upgrade -y --setopt=install_weak_deps=False "${core[@]}" "${kde[@]}" "${gnome[@]}"
        expected=$(rpm -qp --qf '%{VERSION}-%{RELEASE}' "${core[0]}")
        for component in core kde gnome; do
            test "$(rpm -q --qf '%{VERSION}-%{RELEASE}' gitmun-shell-$component)" = "$expected"
        done
    fi
else
    "${install[@]}" "${core[@]}" "${kde[@]}"
    test -f "$plugin"
    test ! -f "$extension"
    if command -v nautilus; then exit 1; fi
    "${install[@]}" "${gnome[@]}"
fi
test -f "$plugin"
test -f "$extension"
if command -v gitmun; then exit 1; fi
test -x /usr/bin/gitmun-shell-core
test -f "$libdir/gitmun-shell/libgitmun_shell_core.so"
mkdir /tmp/notes
GITMUN_EXE=/usr/bin/echo /usr/bin/gitmun-shell-core open /tmp/notes | grep -Fx -- '--reuse-window open /tmp/notes'
python3 - <<'PY'
import gi
import sys
from pathlib import Path
versions = [path.stem.split('-')[1] for path in Path('/usr').glob('lib*/**/girepository-1.0/Nautilus-4.*.typelib')]
print('Nautilus bindings', versions)
gi.require_version('Nautilus', max(versions))
sys.path.insert(0, '/usr/share/nautilus-python/extensions')
import gitmun
assert len(gitmun.menu_actions(['/tmp/notes'])) == 4
PY
"${remove[@]}" gitmun-shell-kde
test ! -f "$plugin"
test -f "$extension"
test -x /usr/bin/gitmun-shell-core
"${install[@]}" "${kde[@]}"
"${remove[@]}" gitmun-shell-gnome
test -f "$plugin"
test ! -f "$extension"
"${remove[@]}" gitmun-shell-kde gitmun-shell-core
test ! -e /usr/bin/gitmun-shell-core
grep -Fx original ~/.config/gitmun-shell/config.toml
grep -Fx original ~/.local/bin/gitmun-shell-core
CHECK
