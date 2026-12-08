#!/usr/bin/env bash
set -euo pipefail

# === USER SETTINGS ===
IP="192.168.1.222"
DELAY=30   # Seconds from ON to automatic OFF
PYTHON="/opt/homeassistant/.venv/bin/python3"
CONFIG="/mnt/dietpi_userdata/homeassistant/.storage/core.config_entries"
# =====================

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

case "${1:-set}" in
    set)     ARGS=(--seconds "$DELAY") ;;
    status)  ARGS=(--status) ;;
    disable) ARGS=(--disable) ;;
    *) echo "Usage: bash $0 [set|status|disable]" >&2; exit 2 ;;
esac

exec "$PYTHON" "$SCRIPT_DIR/tuya_inching.py" --ip "$IP" --config "$CONFIG" "${ARGS[@]}"
