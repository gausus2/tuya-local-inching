#!/usr/bin/env bash
set -euo pipefail

# === USER SETTINGS ===
IP="192.168.1.222"
DELAY=30   # Default seconds from ON to automatic OFF
PYTHON="/opt/homeassistant/.venv/bin/python3"
CONFIG="/mnt/dietpi_userdata/homeassistant/.storage/core.config_entries"
# =====================

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

run_python() {
    "$PYTHON" "$SCRIPT_DIR/tuya_inching.py" --ip "$IP" --config "$CONFIG" "$@"
}

check_ping() {
    echo "Checking $IP ..."
    if ping -c 1 -W 2 "$IP"; then
        echo "Ping OK"
    else
        echo "WARNING: No ping response. Trying Tuya TCP anyway (ICMP may be blocked)." >&2
    fi
}

ask_delay() {
    local input
    while true; do
        read -r -p "Delay in seconds [$DELAY]: " input || return 1
        input=${input:-$DELAY}
        if [[ "$input" =~ ^[0-9]{1,5}$ ]] && (( 10#$input >= 1 && 10#$input <= 65535 )); then
            DELAY=$((10#$input))
            return 0
        fi
        echo "Enter 1-65535 seconds (device limits may be lower)."
    done
}

case "${1:-menu}" in
    set)     check_ping; run_python --seconds "$DELAY"; exit ;;
    status)  check_ping; run_python --status; exit ;;
    disable) check_ping; run_python --disable; exit ;;
    menu) ;;
    *) echo "Usage: bash $0 [menu|set|status|disable]" >&2; exit 2 ;;
esac

echo "=== TUYA LOCAL INCHING ==="
echo "WiFi is needed for programming only."
echo "Stop Home Assistant and close the Tuya app before programming."
echo "Use a lamp for testing. Relay must be OFF before changes."
read -r -p "Smartplug IP address [$IP]: " input || exit 1
IP=${input:-$IP}
if [[ ! "$IP" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; then
    echo "Invalid IPv4 address" >&2; exit 2
fi
IFS=. read -r -a octets <<< "$IP"
for octet in "${octets[@]}"; do
    if (( 10#$octet > 255 )); then
        echo "Invalid IPv4 address" >&2; exit 2
    fi
done
check_ping

while true; do
    echo
    echo "=== TUYA LOCAL INCHING | $IP ==="
    if ! run_python --summary; then
        echo "Cannot read current settings. Check WiFi, IP, local key and competing connections."
        exit 1
    fi
    echo
    echo "1) Enable / change delay"
    echo "2) Disable delay (normal ON/OFF)"
    echo "3) Full device status"
    echo "4) Refresh"
    echo "0) Exit"
    read -r -p "Choose: " choice || exit 0
    case "$choice" in
        1) ask_delay || exit 0
           read -r -p "Program automatic OFF after $DELAY seconds? [y/N]: " confirm || exit 0
           if [[ "$confirm" =~ ^[yY]$ ]]; then
               run_python --seconds "$DELAY" || echo "Programming failed; check status before retrying."
           fi ;;
        2) read -r -p "Disable automatic OFF? [y/N]: " confirm || exit 0
           if [[ "$confirm" =~ ^[yY]$ ]]; then
               run_python --disable || echo "Programming failed; check status before retrying."
           fi ;;
        3) run_python --status || echo "Status failed." ;;
        4) ;;
        0) exit 0 ;;
        *) echo "Invalid selection." ;;
    esac
done
