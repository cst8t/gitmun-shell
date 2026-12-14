#!/bin/sh
set -eu
directory=$(dirname -- "$0")
launcher="$directory/gitmun-shell-core"
if [ ! -x "$launcher" ]; then
    launcher="$directory/../target/release/gitmun-shell-core"
fi
if [ ! -x "$launcher" ]; then
    echo "Build the launcher with cargo build --locked --release -p gitmun-shell-launcher -p gitmun-shell-core." >&2
    exit 1
fi
exec "$launcher" uninstall "$@"
