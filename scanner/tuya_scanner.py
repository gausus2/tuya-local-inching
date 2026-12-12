#!/usr/bin/env python3
import ipaddress
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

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
            print(log.read_text(errors="replace"))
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

def main():
    devices = []
    scanned = False
    while True:
        print("\n=== TUYA NETWORK SCANNER ===")
        print("1) Scan network\n2) Continuous discovery\n3) Device details\n4) Export JSON\n0) Exit")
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
