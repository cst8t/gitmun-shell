#!/usr/bin/env bash
set -euo pipefail

source_dir=$(realpath "${1:?expected workspace directory}")
output=$(realpath -m "${2:?expected output tarball}")
payload=$(mktemp -d)
trap 'rm -rf "$payload"' EXIT
cd "$payload"
mkdir .cargo
cargo vendor --locked --versioned-dirs --manifest-path "$source_dir/Cargo.toml" vendor > .cargo/config.toml
test -s .cargo/config.toml
tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner --mode='u+rwX,go+rX,go-w' \
    -cJf "$output" .cargo vendor
