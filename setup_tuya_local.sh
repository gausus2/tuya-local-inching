#!/usr/bin/env bash
set -euo pipefail

VERSION="${VERSION:-2026.10.0}"
HA_DIR="${HA_DIR:-/mnt/dietpi_userdata/homeassistant}"
SERVICE="${SERVICE:-home-assistant}"
HA_PYTHON="${HA_PYTHON:-/opt/homeassistant/.venv/bin/python3}"
DEST="$HA_DIR/custom_components/tuya_local"

[[ $EUID == 0 ]] || { echo "Run as root."; exit 1; }
[[ -d "$HA_DIR/.storage" && -x "$HA_PYTHON" ]] || { echo "Home Assistant installation not found."; exit 1; }
for cmd in git systemctl stat; do
    command -v "$cmd" >/dev/null || { echo "Missing: $cmd"; exit 1; }
done
echo "=== SETUP TUYA LOCAL (make-all) ==="
echo "Home Assistant: $HA_DIR"
if [[ -t 0 ]]; then
    read -r -p "Tuya Local version [$VERSION]: " selected
    VERSION="${selected:-$VERSION}"
fi
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "Invalid version (expected YYYY.M.P)."; exit 1; }
echo "Version: $VERSION"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
git clone --depth 1 --branch "$VERSION" https://github.com/make-all/tuya-local.git "$work/source"
SRC="$work/source/custom_components/tuya_local"
"$HA_PYTHON" - "$SRC/manifest.json" "$VERSION" <<'PY'
import json, sys
with open(sys.argv[1]) as f:
    m = json.load(f)
assert m["domain"] == "tuya_local" and m["version"] == sys.argv[2], "Unexpected integration or version"
print("Verified manifest:", m["version"])
print("Requirements:", ", ".join(m.get("requirements", [])))
PY
[[ -f "$SRC/config_flow.py" && -d "$SRC/devices" ]] || { echo "Incomplete source."; exit 1; }
owner="$(stat -c '%u:%g' "$HA_DIR/.storage")"
mkdir -p "$HA_DIR/custom_components"
stage="$(mktemp -d "$HA_DIR/custom_components/.tuya-local-stage.XXXXXX")"
cp -a "$SRC/." "$stage/"
chown -R "$owner" "$stage"
backup=""
if [[ -e "$DEST" ]]; then
    backup="$HA_DIR/tuya_local-backup-$(date +%Y%m%d-%H%M%S)-$$"
fi
was_active=0
if systemctl is-active --quiet "$SERVICE"; then was_active=1; fi
systemctl stop "$SERVICE"
if [[ -n "$backup" ]]; then
    if ! mv -- "$DEST" "$backup"; then
        (( was_active == 0 )) || systemctl start "$SERVICE"
        exit 1
    fi
    echo "Previous integration backed up: $backup"
fi
if ! mv -- "$stage" "$DEST"; then
    [[ -z "$backup" ]] || mv -- "$backup" "$DEST"
    (( was_active == 0 )) || systemctl start "$SERVICE"
    exit 1
fi
systemctl start "$SERVICE"
echo "Installed Tuya Local $VERSION."
echo "Home Assistant installs integration dependencies when needed."
echo "Open Settings > Devices & services > Add integration > Tuya Local."
echo "Choose cloud-assisted setup and authorize using your phone QR workflow."
echo "No device pairing, firmware or existing HA configuration was changed."
echo "Check startup: journalctl -u $SERVICE -n 60 --no-pager"
