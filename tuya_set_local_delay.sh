#!/usr/bin/env bash
set -euo pipefail

# === USER SETTINGS ===
IP="192.168.1.222"
DELAY=30   # Default seconds from ON to automatic OFF
CONFIG="${CONFIG:-/mnt/dietpi_userdata/homeassistant/.storage/core.config_entries}"
# =====================

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

PYTHON="${PYTHON:-$SCRIPT_DIR/.venv/bin/python}"
if [[ ! -x "$PYTHON" ]]; then
    python3 -m venv "$SCRIPT_DIR/.venv" || { echo "Install python3-venv and retry."; exit 1; }
fi
if ! "$PYTHON" -c 'import tinytuya; assert tinytuya.__version__ == "1.20.0"' 2>/dev/null; then
    "$PYTHON" -m pip install -r "$SCRIPT_DIR/requirements.txt"
fi

manual=0
prepare_credentials() {
    if "$PYTHON" - "$CONFIG" "$IP" <<'PY'
import json, sys
try:
    with open(sys.argv[1]) as f:
        entries = json.load(f)["data"]["entries"]
    matches = [e["data"] for e in entries if e.get("domain") == "tuya_local" and e.get("data", {}).get("host") == sys.argv[2]]
    ok = len(matches) == 1 and matches[0].get("device_id") and matches[0].get("local_key")
except (OSError, ValueError, KeyError):
    ok = False
sys.exit(0 if ok else 1)
PY
    then
        echo "Local Key found in Home Assistant configuration."
    else
        echo "No matching HA credentials. Enter device information manually."
        read -r -p "Device ID [${DISCOVERED_ID:-}]: " DEVICE_ID || exit 1
        DEVICE_ID=${DEVICE_ID:-${DISCOVERED_ID:-}}
        read -r -p "Protocol version [${DISCOVERED_VERSION:-3.5}]: " PROTOCOL || exit 1
        PROTOCOL=${PROTOCOL:-${DISCOVERED_VERSION:-3.5}}
        read -r -s -p "Local Key (hidden, not saved): " LOCAL_KEY || exit 1
        echo
        [[ -n "$DEVICE_ID" && -n "$LOCAL_KEY" && "$PROTOCOL" =~ ^3\.[345]$ ]] || { echo "Invalid credentials."; exit 1; }
        manual=1
    fi
}

run_python() {
    if (( manual )); then
        printf '%s\n' "$DEVICE_ID" "$PROTOCOL" "$LOCAL_KEY" |
            "$PYTHON" "$SCRIPT_DIR/tuya_set_local_delay.py" --ip "$IP" --config "$CONFIG" --manual-stdin "$@"
    else
        "$PYTHON" "$SCRIPT_DIR/tuya_set_local_delay.py" --ip "$IP" --config "$CONFIG" "$@"
    fi
}

check_ping() {
    local output stats avg
    printf 'Checking %s ... ' "$IP"
    if output=$(LC_ALL=C ping -q -c 5 -W 3 "$IP" 2>&1); then
        stats=$(awk '/packets transmitted/ {printf "%s/%s replies, %s loss", $4, $1, $6}' <<< "$output")
        avg=$(awk -F/ '/^rtt |^round-trip / {printf "%.2f ms avg", $5}' <<< "$output")
        if [[ -t 1 ]]; then printf '\033[1;32mOK\033[0m'; else printf 'OK'; fi
        [[ -z "$stats" ]] || printf ' | %s' "$stats"
        [[ -z "$avg" ]] || printf ' | %s' "$avg"
        printf '\n'
    else
        printf 'WARNING: Ping failed; trying Tuya TCP anyway (ICMP may be blocked).\n'
        printf '%s\n' "$output" >&2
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

HA_STOPPED_BY_SCRIPT=0

restore_ha() {
    local rc=$? answer
    trap - EXIT
    if (( HA_STOPPED_BY_SCRIPT )); then
        echo
        if read -r -p "Start Home Assistant again? [n/Y]: " answer; then
            if [[ -z "$answer" || "$answer" =~ ^[yY]$ ]]; then
                if systemctl start home-assistant; then
                    echo "Home Assistant started."
                else
                    echo "Failed to start Home Assistant. Run: systemctl start home-assistant" >&2
                    (( rc != 0 )) || rc=1
                fi
            else
                echo "Home Assistant remains stopped."
            fi
        else
            echo "Home Assistant remains stopped. Run: systemctl start home-assistant" >&2
        fi
    fi
    exit "$rc"
}

check_ha() {
    local answer
    if command -v systemctl >/dev/null 2>&1 && systemctl is-active --quiet home-assistant; then
        echo "Home Assistant detected: RUNNING"
        echo "Stopping Home Assistant temporarily stops all its automations."
        read -r -p "Stop Home Assistant? [n/Y]: " answer || exit 1
        if [[ -z "$answer" || "$answer" =~ ^[yY]$ ]]; then
            if systemctl stop home-assistant; then
                HA_STOPPED_BY_SCRIPT=1
                echo "Home Assistant stopped."
            else
                echo "Unable to stop Home Assistant. Check permissions." >&2
                exit 1
            fi
        else
            echo "Home Assistant remains running. Discovery or local connections may fail."
        fi
    fi
}

trap restore_ha EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

case "${1:-menu}" in
    set)     check_ha; check_ping; prepare_credentials; run_python --seconds "$DELAY"; exit ;;
    status)  check_ha; check_ping; prepare_credentials; run_python --status; exit ;;
    disable) check_ha; check_ping; prepare_credentials; run_python --disable; exit ;;
    menu) ;;
    *) echo "Usage: bash $0 [menu|set|status|disable]" >&2; exit 2 ;;
esac

echo "=== TUYA SET LOCAL DELAY ==="
echo "WiFi is needed for programming only."
echo "Close the Tuya app before programming."
echo "Use a lamp for testing. Relay must be OFF before changes."
check_ha
# Reuse the standalone scanner; progress goes to the terminal, selection data to stdout.
discovered=""
if discovered=$("$PYTHON" - "$SCRIPT_DIR/scanner" <<'PY'
import contextlib, sys
sys.path.insert(0, sys.argv[1])
from tuya_scanner import scan
try:
    with contextlib.redirect_stdout(sys.stderr):
        devices = scan()
except (OSError, ValueError, RuntimeError) as exc:
    print(f"Discovery unavailable: {exc}", file=sys.stderr)
    sys.exit(1)
for d in devices:
    print(d["ip"], d["version"], d["mac"] or "-", d["product_id"] or "-", d["device_id"] or "-", sep="|")
PY
); then
    echo
else
    echo "Discovery failed. You can still enter an IP manually."
    discovered=""
fi
declare -a candidates=() versions=() ids=()
echo "Potential Tuya devices (DP44 support not yet verified):"
while IFS='|' read -r addr ver mac product id; do
    [[ -n "$addr" ]] || continue
    candidates+=("$addr")
    versions+=("$ver")
    ids+=("$id")
    printf '%d) %-15s | v%-4s | %-17s | %s\n' "${#candidates[@]}" "$addr" "$ver" "$mac" "$product"
done <<< "$discovered"
(( ${#candidates[@]} > 0 )) || echo "No devices discovered."
read -r -p "Choose device number or enter IP [$IP]: " input || exit 1
if [[ "$input" =~ ^[1-9][0-9]{0,5}$ ]]; then
    (( input <= ${#candidates[@]} )) || { echo "Invalid selection."; exit 1; }
    IP="${candidates[input-1]}"
else
    IP=${input:-$IP}
fi
DISCOVERED_ID=""
DISCOVERED_VERSION=""
for i in "${!candidates[@]}"; do
    if [[ "${candidates[i]}" == "$IP" ]]; then
        DISCOVERED_ID="${ids[i]}"
        DISCOVERED_VERSION="${versions[i]}"
        [[ "$DISCOVERED_ID" != "-" ]] || DISCOVERED_ID=""
        [[ "$DISCOVERED_VERSION" =~ ^3\.[345]$ ]] || DISCOVERED_VERSION=""
        break
    fi
done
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
prepare_credentials

relay_warning() {
    if [[ -t 1 ]]; then
        printf '\033[1;5;31mWARNING: Relay is ON! Switch it OFF before programming.\033[0m\n'
    else
        echo 'WARNING: Relay is ON! Switch it OFF before programming.'
    fi
}

while true; do
    echo
    echo "=== TUYA SET LOCAL DELAY | $IP ==="
    if ! summary=$(run_python --summary); then
        echo "Cannot read current settings. Check WiFi, IP, local key and competing connections."
        exit 1
    fi
    printf '%s\n' "$summary"
    relay_off=0
    if grep -qx 'Relay: OFF' <<< "$summary"; then
        relay_off=1
    fi
    echo
    if (( relay_off )); then
        echo "1) Enable / change delay  OFF"
        echo "2) Disable delay (normal ON/OFF)"
    else
        relay_warning
        if [[ -t 1 ]]; then
            printf '\033[2m1) Enable / change delay  OFF [LOCKED]\n2) Disable delay [LOCKED]\033[0m\n'
        else
            echo "1) Enable / change delay  OFF [LOCKED]"
            echo "2) Disable delay [LOCKED]"
        fi
        echo "Switch relay OFF and select 4 to refresh."
    fi
    echo "3) Full device status"
    echo "4) Refresh"
    echo "5) Identify device (ON/OFF)"
    echo "0) Exit"
    read -r -p "Choose: " choice || exit 0
    case "$choice" in
        1) if (( ! relay_off )); then relay_warning; continue; fi
           ask_delay || exit 0
           read -r -p "Program automatic OFF after $DELAY seconds? [y/N]: " confirm || exit 0
           if [[ "$confirm" =~ ^[yY]$ ]]; then
               run_python --seconds "$DELAY" || echo "Programming failed; check status before retrying."
           fi ;;
        2) if (( ! relay_off )); then relay_warning; continue; fi
           read -r -p "Disable automatic OFF? [y/N]: " confirm || exit 0
           if [[ "$confirm" =~ ^[yY]$ ]]; then
               run_python --disable || echo "Programming failed; check status before retrying."
           fi ;;
        3) run_python --status || echo "Status failed." ;;
        4) ;;
        5) run_python --identify || echo "Identification failed; check actual relay status." ;;
        0) exit 0 ;;
        *) echo "Invalid selection." ;;
    esac
done
