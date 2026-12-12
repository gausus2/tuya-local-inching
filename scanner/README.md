# Standalone Tuya scanner

Run `bash scanner/tuya_scanner.sh` from the repository root, or `bash tuya_scanner.sh` from this directory. Requires Python 3 with venv support (`apt install python3-venv` on Debian/DietPi if needed). First run installs TinyTuya 1.20.0 into scanner/.venv; internet is needed for installation only. Subsequent scans run locally. No Home Assistant, cloud credentials, local keys or nmap required.

The scanner uses TinyTuya's UDP discovery on the local network. It does not write datapoints. Devices that do not advertise or are separated by broadcast filtering may be missed. A router WAN forwarding block is not required. Keep the generated snapshot.json private because it contains device identifiers.

To repair the existing inching/explorer tools without modifying Home Assistant's Python installation, use the scanner virtual environment via their PYTHON_BIN override if supported by your checked-out scripts; otherwise inspect their Python setting first. Those tools still require their existing device credentials.
