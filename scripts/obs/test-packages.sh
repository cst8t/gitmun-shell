#!/usr/bin/env bash
set -euo pipefail

if [[ ${1:-} == --inside ]]; then
    kind=$2
    case "$kind" in
        debian)
            echo 'deb http://deb.debian.org/debian trixie-backports main' > /etc/apt/sources.list.d/backports.list
            apt-get update
            DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends build-essential cmake debhelper dpkg-dev libkf6coreaddons-dev libkf6kio-dev pkg-config qt6-base-dev xz-utils
            DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends -t trixie-backports cargo rustc
            mkdir -p /build/source
            tar -xJf /inputs/gitmun-shell-*.tar.xz -C /build/source --strip-components=1
            cp /inputs/vendor.tar.xz /build/source/
            mkdir -p /build/source/debian
            cp /inputs/debian.control /build/source/debian/control
            cp /inputs/debian.rules /build/source/debian/rules
            cp /inputs/debian.changelog /build/source/debian/changelog
            for package in core kde gnome; do
                cp "/inputs/debian.gitmun-shell-$package.install" "/build/source/debian/gitmun-shell-$package.install"
            done
            chmod +x /build/source/debian/rules
            cd /build/source
            dpkg-buildpackage -b -us -uc
            cp /build/gitmun-shell-{core,kde,gnome}_*.deb /output/
            for package in core kde gnome; do
                archive=(/output/gitmun-shell-"$package"_*.deb)
                test "${#archive[@]}" -eq 1
                dpkg-deb --info "${archive[0]}"
                dpkg-deb --contents "${archive[0]}"
            done
            dpkg-deb -f /output/gitmun-shell-core_*.deb Suggests | grep -Fx gitmun
            if dpkg-deb -f /output/gitmun-shell-core_*.deb Depends | grep -Eq '(^|, )[[:space:]]*gitmun([ ,(]|$)'; then exit 1; fi
            ;;
        fedora)
            dnf -y install rpm-build fedora-logos pinentry-qt hicolor-icon-theme cmake gcc-c++ make cargo rust cmake-filesystem kf6-kio-devel kf6-kcoreaddons-devel qt6-qtbase-devel xz
            mkdir -p /build/rpmbuild/{SOURCES,SPECS,RPMS,SRPMS,BUILD,BUILDROOT}
            cp /inputs/gitmun-shell-*.tar.xz /inputs/vendor.tar.xz /build/rpmbuild/SOURCES/
            cp /inputs/gitmun-shell.spec /build/rpmbuild/SPECS/
            rpmbuild -bb --define '_topdir /build/rpmbuild' /build/rpmbuild/SPECS/gitmun-shell.spec
            find /build/rpmbuild/RPMS -name 'gitmun-shell-*-[0-9]*.rpm' ! -name '*-debug*.rpm' -exec cp {} /output/ \;
            for package in core kde gnome; do
                archive=(/output/gitmun-shell-"$package"-[0-9]*.rpm)
                test "${#archive[@]}" -eq 1
                rpm -qpi "${archive[0]}"
                rpm -qpl "${archive[0]}"
                rpm -qpR "${archive[0]}"
            done
            rpm -qp --suggests /output/gitmun-shell-core-[0-9]*.rpm | grep -Fx gitmun
            if rpm -qpR /output/gitmun-shell-core-[0-9]*.rpm | grep -Eq '^gitmun([[:space:]]|$)'; then exit 1; fi
            ;;
        *) exit 2 ;;
    esac
    chown "$3:$4" /output/gitmun-shell-*
    exit
fi

if [[ $# != 3 || ( $1 != debian && $1 != fedora ) ]]; then
    echo "Usage: $0 <debian|fedora> <input-directory> <output-directory>" >&2
    exit 2
fi
kind=$1
input=$(realpath "$2")
mkdir -p "$3"
output=$(realpath "$3")
script=$(realpath "$0")
case "$kind" in
    debian) image=debian:trixie ;;
    fedora) image=fedora:44 ;;
esac
docker run --rm -v "$input:/inputs:ro" -v "$output:/output" -v "$script:/test-packages.sh:ro" "$image" bash /test-packages.sh --inside "$kind" "$(id -u)" "$(id -g)"
