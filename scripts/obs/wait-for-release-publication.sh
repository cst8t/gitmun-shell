#!/usr/bin/env bash
set -euo pipefail
script_dir=$(cd "$(dirname "$0")" && pwd)
poll_seconds=${OBS_POLL_SECONDS:-60}
timeout_seconds=${OBS_WAIT_TIMEOUT_SECONDS:-21600}
[[ "$poll_seconds" =~ ^[1-9][0-9]*$ && "$timeout_seconds" =~ ^[1-9][0-9]*$ ]] || { echo 'Invalid OBS polling interval or timeout' >&2; exit 1; }
started_at=$SECONDS
while true; do
  set +e
  python3 "$script_dir/check-release-readiness.py"
  status=$?
  set -e
  case "$status" in
    0) exit 0 ;;
    1) exit 1 ;;
    2)
      if (( SECONDS - started_at >= timeout_seconds )); then
        echo "Timed out after ${timeout_seconds}s waiting for OBS publication" >&2
        exit 1
      fi
      sleep "$poll_seconds"
      ;;
    *) echo "Unexpected readiness status: $status" >&2; exit 1 ;;
  esac
done
