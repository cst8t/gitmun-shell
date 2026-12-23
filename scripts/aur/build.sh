#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
revision=${1:-HEAD}
output=$(realpath -m "${2:?expected a fresh output directory}")
mkdir -p "$(dirname "$output")"
mkdir "$output"
if [[ $revision == HEAD ]]; then
    version=0.0.0
    archive="gitmun-shell-$version.tar.gz"
    git archive --prefix="gitmun-shell-$version/" --format=tar.gz HEAD > "$output/$archive"
elif [[ $revision =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]]; then
    version=${revision#v}
    archive="gitmun-shell-$version.tar.gz"
    curl -fsSL --retry 3 "https://github.com/cst8t/gitmun-shell/archive/refs/tags/$revision.tar.gz" -o "$output/$archive"
    gzip -dc "$output/$archive" > "$output/source.tar"
    [[ $(git get-tar-commit-id < "$output/source.tar") == "$(git rev-parse HEAD)" ]]
    rm "$output/source.tar"
else
    echo "Expected HEAD or a vMAJOR.MINOR.PATCH tag" >&2
    exit 1
fi
checksum=$(sha256sum "$output/$archive" | cut -d' ' -f1)
for name in gitmun-shell-{core,kde,gnome}; do
    mkdir "$output/$name"
    sed -e "s/^pkgver=.*/pkgver=$version/" -e "s/^sha256sums=.*/sha256sums=('$checksum')/" \
        "packaging/aur/$name/PKGBUILD" > "$output/$name/PKGBUILD"
    docker run --rm -v "$output:/packages" -v "$PWD/scripts/aur/container.sh:/build.sh:ro" \
        archlinux:base-devel bash /build.sh "$name" "$archive"
done
