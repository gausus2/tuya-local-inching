# Standalone Tuya scanner

Run `bash scanner/tuya_scanner.sh` from the repository root, or `bash tuya_scanner.sh` from this directory. Requires Python 3 with venv support (`apt install python3-venv` on Debian/DietPi if needed). First run installs TinyTuya 1.20.0 into scanner/.venv; internet is needed for installation only. Subsequent scans run locally. No Home Assistant, cloud credentials, local keys or nmap required.

The scanner uses TinyTuya's UDP discovery on the local network. It does not write datapoints. Devices that do not advertise or are separated by broadcast filtering may be missed. A router WAN forwarding block is not required. Keep the generated snapshot.json private because it contains device identifiers.

The renamed `tuya_set_local_delay.sh` tool creates its own repository-local virtual environment and reuses this scanner for startup discovery. Explorer still uses the Home Assistant Python environment. Authenticated device control requires a Local Key.

## Interactive menu

1 scans the LAN, 2 repeats scans until Ctrl+C, 3 shows the latest device details, 4 exports the latest result to scan_results.json, and 5 identifies a selected smartplug using authenticated ON/OFF commands. Use only a harmless test load. MAC addresses missing from broadcasts are looked up in the Linux neighbor cache (which may be stale). No active ARP probing is performed. Each scan uses a temporary directory and does not load saved local keys. The table represents the current scan, not a guarantee of all devices on the LAN. Keep exported identifiers private.
