#!/usr/bin/env python3
import getpass
import ipaddress
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import tinytuya

MAC = re.compile(r"^(?:[0-9a-f]{2}:){5}[0-9a-f]{2}$", re.I)

def neighbor(ip):
    try:
        result = subprocess.run(["ip", "neigh", "show", ip],
                                capture_output=True, text=True, timeout=3)
        for line in result.stdout.splitlines():
            fields = line.split()
            if fields and fields[0] == ip and "lladdr" in fields:
                value = fields[fields.index("lladdr") + 1]
                if MAC.fullmatch(value):
                    return value.upper()
    except (OSError, subprocess.TimeoutExpired, IndexError):
        pass
    return ""

def scan():
    # Isolate scans from any saved credentials or old snapshots.
    with tempfile.TemporaryDirectory() as directory:
        log = Path(directory) / "discovery.log"
        start = time.monotonic()
        found = set()
        with log.open("w") as output:
            process = subprocess.Popen(
                [sys.executable, "-u", "-m", "tinytuya", "scan"],
                cwd=directory, stdout=output, stderr=subprocess.STDOUT)
            try:
                while True:
                    report = log.read_text(errors="replace")
                    found.update(re.findall(r"Address\s*=\s*(\d+\.\d+\.\d+\.\d+)", report))
                    elapsed = int(time.monotonic() - start)
                    print(f"\rDiscovery: {len(found)} devices | {elapsed} sec", end="", flush=True)
                    if process.poll() is not None:
                        break
                    time.sleep(0.2)
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                print()
        snapshot = Path(directory) / "snapshot.json"
        if process.returncode or not snapshot.exists():
            report = log.read_text(errors="replace")
            if "Address already in use" in report or "[Errno 98]" in report:
                raise RuntimeError("UDP discovery port already in use. Stop Home Assistant or another running Tuya scanner and retry.")
            print(report)
            raise RuntimeError("Discovery did not produce a fresh snapshot")
        raw = json.loads(snapshot.read_text())
    devices = {}
    for item in raw.get("devices", []):
        try:
            ip = str(ipaddress.IPv4Address(item.get("ip", "")))
        except ValueError:
            continue
        mac = str(item.get("mac") or "")
        source = "broadcast" if MAC.fullmatch(mac) else ""
        if not source:
            mac = neighbor(ip)
            source = "neighbor cache" if mac else "unknown"
        devices[ip] = {
            "ip": ip, "version": str(item.get("ver") or item.get("version") or "?"),
            "mac": mac.upper(), "mac_source": source,
            "product_id": item.get("productKey") or "",
            "device_id": item.get("id") or item.get("gwId") or "",
            "type": item.get("dev_type") or "",
        }
    return sorted(devices.values(), key=lambda d: ipaddress.IPv4Address(d["ip"]))

def show(devices):
    print("\nIP ADDRESS       VER   MAC ADDRESS         PRODUCT ID")
    print("-" * 65)
    for d in devices:
        print(f'{d["ip"]:16} {d["version"]:5} {d["mac"] or "-":19} {d["product_id"] or "-"}')
    print("-" * 65)
    print(f"Found: {len(devices)} devices (current scan)")

HA_CONFIG = Path("/mnt/dietpi_userdata/homeassistant/.storage/core.config_entries")

def find_key(device_id):
    # Match by device ID, never just by an IP that could have changed.
    try:
        entries = json.loads(HA_CONFIG.read_text())["data"]["entries"]
    except (OSError, ValueError, KeyError):
        return ""
    keys = set()
    for entry in entries:
        data = entry.get("data", {})
        candidates = []
        if entry.get("domain") == "tuya_local":
            candidates.append(data)
        elif entry.get("domain") == "localtuya":
            item = data.get("devices", {}).get(device_id, {})
            if isinstance(item, dict):
                candidates.append(dict(item, device_id=device_id))
        for item in candidates:
            if item.get("device_id") == device_id and item.get("local_key"):
                keys.add(item["local_key"])
    return next(iter(keys)) if len(keys) == 1 else ""

def identify(devices):
    if not devices:
        print("Scan first.")
        return
    print("\nUse only your own smartplugs with a harmless test load (lamp).")
    print("Never switch a router, medical equipment or other critical load.")
    for i, item in enumerate(devices, 1):
        print(f'{i}) {item["ip"]} | {item["mac"] or "-"}')
    choice = input("Select device (0 = back): ").strip()
    if choice == "0":
        return
    if not choice.isdigit() or not 1 <= int(choice) <= len(devices):
        print("Invalid selection.")
        return
    item = devices[int(choice) - 1]
    device_id = item["device_id"] or input("Device ID: ").strip()
    if not device_id:
        print("Device ID required.")
        return
    key = find_key(device_id)
    if key:
        print("Local Key found in Home Assistant configuration.")
    else:
        key = getpass.getpass("Local Key (hidden, not saved): ")
    if not key:
        print("Local Key required.")
        return
    version = float(item["version"])
    if version not in (3.3, 3.4, 3.5):
        print("Unsupported version for identification.")
        return
    device = tinytuya.OutletDevice(device_id, item["ip"], key)
    device.set_version(version)
    device.set_socketTimeout(5)
    identify_relay(device, item["ip"])

def identify_relay(device, ip, terminal=None):
    def ask(prompt):
        if terminal is None:
            return input(prompt)
        print(prompt, end="", flush=True)
        value = terminal.readline()
        if not value:
            raise EOFError("Terminal input closed")
        return value.rstrip("\n")
    print("Use only a harmless test load (lamp). Never switch critical equipment.")
    def read():
        result = device.status()
        state = result.get("dps", {}).get("1") if isinstance(result, dict) else None
        if type(state) is not bool:
            raise RuntimeError("Cannot verify DP 1; no further commands sent. Check key and competing connections.")
        return state
    try:
        state = read()
        print(f'IP: {ip} | Relay: {"ON" if state else "OFF"}')
        if ask("Confirm this is a safe test load (type YES): ").strip() != "YES":
            return
        while True:
            command = ask("1) ON  2) OFF  3) Read status  0) Back: ").strip()
            if command == "0":
                break
            if command in ("1", "2"):
                wanted = command == "1"
                response = device.set_value(1, wanted)
                if isinstance(response, dict) and ("Error" in response or "Err" in response):
                    print("Command not acknowledged; checking actual state.")
                time.sleep(0.3)
                state = read()
                print("Relay:", "ON" if state else "OFF")
                if state != wanted:
                    print("Requested state not verified (check inching or physical switch).")
            elif command == "3":
                print("Relay:", "ON" if read() else "OFF")
            else:
                print("Unknown choice.")
    finally:
        device.close()
        print("Relay left in its current state. Inching settings unchanged.")

def main():
    devices = []
    scanned = False
    while True:
        print("\n=== TUYA NETWORK SCANNER ===")
        print("1) Scan network\n2) Continuous discovery\n3) Device details\n4) Export JSON\n5) Identify device (ON/OFF)\n0) Exit")
        try:
            choice = input("Choose: ").strip()
            if choice == "0":
                return
            if choice in ("1", "2"):
                while True:
                    devices = scan()
                    scanned = True
                    show(devices)
                    if choice == "1":
                        break
                    print("Next scan in 5 seconds. Ctrl+C returns to menu.")
                    time.sleep(5)
            elif choice == "3":
                if not scanned:
                    print("Scan first.")
                    continue
                show(devices)
                print(json.dumps(devices, indent=2))
            elif choice == "5":
                identify(devices)
            elif choice == "4":
                if not scanned:
                    print("Scan first.")
                    continue
                path = Path(__file__).resolve().parent / "scan_results.json"
                path.write_text(json.dumps(devices, indent=2) + "\n")
                print(f"Saved: {path} (contains device identifiers; keep private)")
            else:
                print("Unknown choice.")
        except EOFError:
            return
        except KeyboardInterrupt:
            print("\nStopped.")
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Error: {exc}", file=sys.stderr)

if __name__ == "__main__":
    main()
