#!/usr/bin/env bash
set -euo pipefail
IP="192.168.1.222"
PYTHON="/opt/homeassistant/.venv/bin/python3"
CONFIG="/mnt/dietpi_userdata/homeassistant/.storage/core.config_entries"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
echo "=== TUYA DEVICE EXPLORER (READ ONLY) ==="
echo "Stop Home Assistant and close Tuya app first. Use a lamp."
read -r -p "Smartplug IP address [$IP]: " input || exit 0
IP=${input:-$IP}
if [[ ! "$IP" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then
    echo "Invalid IPv4 address"; exit 2
fi
IFS=. read -r -a octets <<< "$IP"
for octet in "${octets[@]}"; do
    (( 10#$octet <= 255 )) || { echo "Invalid IPv4 address"; exit 2; }
done
ping -c 5 -W 3 "$IP" || echo "Ping failed; TCP may still work."
while true; do
    printf '\n=== TUYA DEVICE EXPLORER | %s ===\n' "$IP"
    echo "1) Read all reported datapoints"
    echo "2) Scan additional datapoints (read only)"
    echo "3) Monitor live datapoint reports"
    echo "4) Device information"
    echo "0) Exit"
    read -r -p "Choose: " choice || exit 0
    case "$choice" in
        1) mode=status ;;
        2) mode=scan ;;
        3) mode=monitor ;;
        4) mode=info ;;
        0) exit 0 ;;
        *) echo "Invalid selection"; continue ;;
    esac
    "$PYTHON" -u "$SCRIPT_DIR/tuya_explorer.py" --ip "$IP" --config "$CONFIG" "$mode" || echo "Operation stopped or failed."
done
