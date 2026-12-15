#!/usr/bin/env bash
set -euo pipefail
: "${OSC_CONFIG:?OSC_CONFIG is required}"
: "${OBS_APIURL:?OBS_APIURL is required}"
: "${OBS_USERNAME:?OBS_USERNAME is required}"
: "${OBS_PASSWORD:?OBS_PASSWORD is required}"
umask 077
python3 - <<'PY'
import configparser
import os

config = configparser.RawConfigParser()
config['general'] = {'apiurl': os.environ['OBS_APIURL']}
config[os.environ['OBS_APIURL']] = {
    'user': os.environ['OBS_USERNAME'],
    'pass': os.environ['OBS_PASSWORD'],
    'credentials_mgr_class': 'osc.credentials.PlaintextConfigFileCredentialsManager',
}
with open(os.environ['OSC_CONFIG'], 'w', encoding='utf-8') as stream:
    config.write(stream)
PY
osc api /about >/dev/null
