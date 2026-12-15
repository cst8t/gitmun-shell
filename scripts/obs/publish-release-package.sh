#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 2 ]]; then
  echo "usage: $0 INPUT_DIR vX.Y.Z" >&2
  exit 1
fi
input_dir=$(cd "$1" && pwd)
tag=$2
[[ "$tag" =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]] || { echo 'Invalid release tag' >&2; exit 1; }
version=${tag#v}
if [[ ${OBS_PUBLISH_ENABLED:-} != true || ${REPOSITORY_VISIBILITY:-} != public ]]; then
  echo 'OBS publication requires a public repository and OBS_PUBLISH_ENABLED=true' >&2
  exit 1
fi
project=home:cst8t:gitmun
package=gitmun-shell
script_dir=$(cd "$(dirname "$0")" && pwd)
required=("gitmun-shell-${version}.tar.xz" vendor.tar.xz _service gitmun-shell.spec gitmun-shell.dsc debian.control debian.rules debian.changelog)
for name in "${required[@]}"; do
  [[ -s "$input_dir/$name" ]] || { echo "Missing input: $name" >&2; exit 1; }
done
python3 - "$input_dir" "$version" <<'PYCODE'
import pathlib
import re
import sys

root, version = pathlib.Path(sys.argv[1]), sys.argv[2]
checks = {
    'gitmun-shell.spec': rf'^Version:\s*{re.escape(version)}\s*$',
    'gitmun-shell.dsc': rf'^Version:\s*{re.escape(version)}-1\s*$',
    'debian.changelog': rf'^gitmun-shell \({re.escape(version)}-1\)',
}
for name, pattern in checks.items():
    if not re.search(pattern, (root / name).read_text(encoding='utf-8'), re.MULTILINE):
        raise SystemExit(f'{name} does not match release version {version}')
PYCODE
for name in debian.gitmun-shell-{core,kde,gnome}.install; do
  [[ -s "$input_dir/$name" ]] || { echo "Missing input: $name" >&2; exit 1; }
  required+=("$name")
done
if grep -q 'LicenseRef-Not-Distributable' "$input_dir/gitmun-shell.spec"; then
  echo "Private test packages cannot be published. Confirm the distribution licence first." >&2
  exit 1
fi
work_dir=$(mktemp -d)
trap 'rm -rf "$work_dir"' EXIT
export OSC_CONFIG="$work_dir/oscrc"
bash "$script_dir/configure-osc.sh"
osc api "/source/$project/$package/_meta" > "$work_dir/package.xml"
python3 - "$work_dir/package.xml" <<'PY'
import sys
import xml.etree.ElementTree as ET
root = ET.parse(sys.argv[1]).getroot()
if root.get('name') != 'gitmun-shell' or root.get('project') != 'home:cst8t:gitmun':
    raise SystemExit('Unexpected OBS package metadata')
flags = root.find('build')
if flags is None or not any(e.tag == 'disable' and e.get('repository') == 'AppImage' and not e.get('arch') for e in flags):
    raise SystemExit('OBS package must explicitly disable AppImage builds')
PY
osc checkout --output-dir "$work_dir/checkout" "$project" "$package"
checkout_dir="$work_dir/checkout"
# Remove only source inputs owned by this publisher.
find "$checkout_dir" -maxdepth 1 -type f -name 'gitmun-shell-*.tar.xz' -delete
for name in "${required[@]}"; do cp "$input_dir/$name" "$checkout_dir/$name"; done
(
  cd "$checkout_dir"
  osc addremove
  changes=$(osc status)
  if [[ -n $changes ]]; then
    osc commit --skip-local-service-run -m "Prepare Gitmun Shell ${version}"
  fi
)
osc api "/source/$project/$package" > "$work_dir/source.xml"
source_hash=$(python3 - "$work_dir/source.xml" "$input_dir" "${required[@]}" <<'PY'
import re
import sys
import xml.etree.ElementTree as ET
import hashlib
from pathlib import Path

source = ET.parse(sys.argv[1]).getroot()
submitted = {entry.get('name'): entry.get('md5') for entry in source.findall('entry')}
for name in sys.argv[3:]:
    with (Path(sys.argv[2]) / name).open('rb') as stream:
        if submitted.get(name) != hashlib.file_digest(stream, 'md5').hexdigest():
            raise SystemExit(f'OBS source differs from submitted file: {name}')
value = source.get('srcmd5', '')
if not re.fullmatch(r'[0-9a-f]{32}', value):
    raise SystemExit('Missing OBS source hash')
print(value)
PY
)
OBS_SOURCE_HASH="$source_hash" OBS_VERSION="$version" bash "$script_dir/wait-for-release-publication.sh"
