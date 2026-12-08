#!/usr/bin/env python3
"""Read-only Tuya LAN diagnostic explorer (TinyTuya 1.20.0)."""
import argparse
import json
import time
from datetime import datetime
from pathlib import Path
import tinytuya

NAMES = {1:"Relay", 9:"Countdown", 17:"Energy", 18:"Current",
         19:"Power", 20:"Voltage", 26:"Fault", 38:"Initial state",
         39:"Overcharge protection", 40:"LED mode", 41:"Child lock",
         42:"Cycle timer (candidate)", 43:"Random timer (candidate)",
         44:"Inching", 49:"RF (candidate)", 50:"RF (candidate)"}


def show(dps):
    for dp, value in sorted(dps.items(), key=lambda item: int(item[0])):
        print(f"DP {dp:>3}  {NAMES.get(int(dp), 'Unknown'):<26} {value!r}")


def get_dps(device):
    result = device.status()
    if not isinstance(result, dict) or not isinstance(result.get("dps"), dict):
        raise SystemExit("ERROR: No valid DP response. Check connection and local key.")
    return result["dps"]


def monitor(device):
    device.set_socketPersistent(True)
    previous = get_dps(device)
    show(previous)
    print("\nListening for unsolicited updates. Press RF buttons; Ctrl+C returns to menu.", flush=True)
    device.set_socketTimeout(1)
    next_heartbeat = time.monotonic() + 10
    while True:
        if time.monotonic() >= next_heartbeat:
            device.heartbeat()
            next_heartbeat = time.monotonic() + 10
        result = device.receive()
        if not isinstance(result, dict):
            continue
        dps = result.get("dps")
        if not isinstance(dps, dict):
            if "Err" in result:
                print("Receive error; reconnect via menu.", flush=True)
                return
            continue
        stamp = datetime.now().isoformat(timespec="milliseconds")
        for dp, value in dps.items():
            if dp not in previous or previous[dp] != value:
                print(f"{stamp} DP {dp} {NAMES.get(int(dp), 'Unknown')}: {previous.get(dp)!r} -> {value!r}", flush=True)
            else:
                print(f"{stamp} DP {dp}: {value!r} (unchanged report)", flush=True)
        previous.update(dps)


def scan(device):
    print("Read-only DP discovery; protocol 3.5 may ignore requested DP lists.")
    baseline = get_dps(device)
    known = dict(baseline)
    for start in range(1, 141, 10):
        device.set_dpsUsed({"1": None})
        device.add_dps_to_request(range(start, min(start+10, 141)))
        result = device.status()
        if isinstance(result, dict) and isinstance(result.get("dps"), dict):
            known.update(result["dps"])
            print(f"Query {start}-{min(start+9,140)}: {len(result['dps'])} DPs")
        else:
            print(f"Query {start}-{min(start+9,140)}: no valid response")
        time.sleep(0.3)
    show(known)
    print("Additional reported DPs:", sorted(set(known)-set(baseline), key=int))
    print("Missing DPs are not proof of unsupported features.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ip", required=True)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("mode", choices=["status", "scan", "monitor", "info"])
    a = p.parse_args()
    entries = json.loads(a.config.read_text())["data"]["entries"]
    matches = [e["data"] for e in entries if e.get("domain") == "tuya_local"
               and e.get("data", {}).get("host") == a.ip]
    if len(matches) != 1:
        raise SystemExit("Expected exactly one matching Tuya Local device")
    data = matches[0]
    version = float(data.get("protocol_version", 3.5))
    if a.mode == "info":
        print(f"Host: {a.ip}\nProtocol: {version}\nTCP port: 6668")
        print(f"Profile: {data.get('type', 'unknown')}\nTinyTuya: {tinytuya.__version__}")
        return
    device = tinytuya.OutletDevice(data["device_id"], a.ip, data["local_key"])
    device.set_version(version)
    device.set_socketTimeout(5)
    device.set_socketRetryLimit(1)
    try:
        if a.mode == "status":
            show(get_dps(device))
        elif a.mode == "scan":
            scan(device)
        else:
            monitor(device)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        device.close()


if __name__ == "__main__":
    main()
