#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
PY="$PWD/.venv/bin/python"
if [[ ! -x "$PY" ]]; then
    python3 -m venv .venv || {
        echo "Install python3-venv and retry." >&2
        exit 1
    }
fi
if ! "$PY" -c 'import tinytuya; assert tinytuya.__version__ == "1.20.0"' 2>/dev/null; then
    "$PY" -m pip install 'tinytuya==1.20.0'
fi
echo "=== TUYA NETWORK DISCOVERY ==="
echo "Local UDP discovery; no Home Assistant or local key required."
echo "Use only on your own or authorized LAN."
exec "$PY" "$PWD/tuya_scanner.py"
