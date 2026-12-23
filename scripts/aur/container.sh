#!/usr/bin/env bash
set -euo pipefail
name=$1
useradd -m builder
cd /home/builder
cp "/packages/$name/PKGBUILD" "/packages/$2" .
runuser -u builder -- makepkg --printsrcinfo > "/packages/$name/.SRCINFO"
mapfile -t dependencies < <(awk '$1 ~ /^(make|check)?depends$/ && $3 !~ /^gitmun-shell-core=/ {print $3}' "/packages/$name/.SRCINFO")
pacman -Syu --needed --noconfirm "${dependencies[@]}"
if [[ $name != gitmun-shell-core ]]; then
    pacman -U --noconfirm /packages/gitmun-shell-core-[0-9]*-x86_64.pkg.tar.zst
fi
runuser -u builder -- makepkg --noconfirm
pacman -U --noconfirm "$name"-[0-9]*-x86_64.pkg.tar.zst
pacman -Qk "$name"
cp "$name"-[0-9]*-x86_64.pkg.tar.zst /packages/
