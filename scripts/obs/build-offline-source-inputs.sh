#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
output=$(realpath -m "${1:?expected output directory}")
revision=${2:-HEAD}
if [[ $revision == HEAD ]]; then
    version=0.1.0
elif [[ $revision =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]]; then
    version=${revision#v}
    revision=refs/tags/$revision
else
    echo "Expected HEAD or a vMAJOR.MINOR.PATCH tag" >&2
    exit 1
fi
commit=$(git rev-parse --verify "$revision^{commit}")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
root=gitmun-shell-$version
mkdir "$work/inputs"
mapfile -t licences < <(git ls-tree --name-only "$commit" -- LICENSE COPYING ATTRIBUTIONS.md)
git archive --prefix="$root/" "$commit" -- Cargo.toml Cargo.lock README.md core linux windows/explorer \
    "${licences[@]}" | xz -c > "$work/inputs/$root.tar.xz"
tar -xJf "$work/inputs/$root.tar.xz" -C "$work"
git archive "$commit" packaging/obs | tar -xf - --strip-components=2 -C "$work/inputs"
scripts/obs/build-cargo-vendor-tarball.sh "$work/$root" "$work/inputs/vendor.tar.xz"
stamp=$(LC_ALL=C date -u -R -d "@$(git show -s --format=%ct "$commit")")
(
    cd "$work/inputs"
    sed -i "s/^Version:.*/Version:        $version/" gitmun-shell.spec
    sed -i "s/^Version:.*/Version: $version-1/;s/^DEBTRANSFORM-TAR:.*/DEBTRANSFORM-TAR: $root.tar.xz/" gitmun-shell.dsc
    sed -i "1s/([^)]*)/($version-1)/;s/^\( -- .*>\)  .*/\1  $stamp/" debian.changelog
    grep -Fx "Version:        $version" gitmun-shell.spec
    grep -Fx "Version: $version-1" gitmun-shell.dsc
    grep -Fx "DEBTRANSFORM-TAR: $root.tar.xz" gitmun-shell.dsc
    grep -F "gitmun-shell ($version-1)" debian.changelog
)
mkdir -p "$(dirname "$output")"
mv -T "$work/inputs" "$output"
