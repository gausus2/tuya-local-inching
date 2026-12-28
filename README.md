# Tuya Set Local Delay (Inching / DP 44)

## Documentation

- [Home Assistant setup and local key retrieval](#3-install-tuya-local-and-retrieve-the-local-key)
- [Home Assistant Tuya discovery, MAC fallback and automatic IP recovery](docs/home-assistant-tuya-mac-fallback.md)
- [Standalone TinyTuya scanner](scanner/README.md)
- [Interactive delay programming](#6-interactive-bash-menu)
- [DP 44 encoding](#7-dp-44-encoding)
- [Offline verification](#8-offline-verification)
- [Read-only device explorer](#read-only-device-explorer)

Program a Tuya WiFi / 433 MHz smart socket to automatically switch OFF after being switched ON. The timer runs inside the device, not Home Assistant or Tuya Cloud. No firmware flashing is needed.

## 1. Tested hardware and software

- AliExpress WiFi 2.4 GHz / Bluetooth / 433 MHz energy-monitoring socket.
- DietPi, Home Assistant Core 2026.8.3, HACS 2.0.5.
- Tuya Local by make-all, version 2026.10.0 (2026.11.2 requires HA 2026.11).
- Device profile: `smartplugv2_energyv2`.
- TinyTuya 1.20.0, protocol 3.5, TCP 6668.
- Example socket IP at the time of testing: 192.168.1.222; HA host: 192.168.1.115. The socket's IP can change with DHCP.

## 2. Pair the socket

1. Install Tuya Smart or Smart Life on the phone.
2. Connect the phone to 2.4 GHz WiFi. Tested DD-WRT settings: N/G mixed, channel 6, HT20, WPA2-PSK AES, no TKIP.
3. Follow the device's user manual to enter pairing mode. On the tested socket, press and hold the physical power button for approximately 5–6 seconds until the indicator starts blinking rapidly. Fast blinking (about two flashes per second) indicates EZ pairing mode; slow blinking indicates AP mode. Fast blinking solved pairing on this unit.
4. Add the socket in the app and supply WiFi credentials. Verify the socket is in the router DHCP leases. A DHCP reservation is optional; when using dynamic DHCP, discover the current IP before connecting.
5. Pair the 433 MHz remote according to the device manual and verify normal ON/OFF with a lamp. Do not use critical equipment as a test load.

## 3. Install Tuya Local and retrieve the local key

Do not confuse **Tuya Local (make-all)** with **LocalTuya (rospogrigio)** or the official cloud-based Tuya integration. No Tuya IoT developer subscription or API keys were needed in this test.

### Option A — Automated terminal installation (DietPi, no HACS)

```bash
git clone https://github.com/gausus2/tuya-local-inching.git
cd tuya-local-inching
bash setup_tuya_local.sh
```

For an existing clone, use `git pull --ff-only` instead of cloning again.

The installer fetches the three latest stable releases from the upstream GitHub Releases API at runtime. Select a numbered release, enter a version manually, or press Enter for **2026.10.0**, tested with HA Core 2026.8.3. If the lookup fails, default and manual selection remain available. Newer releases may require newer Home Assistant versions; check the upstream release notes before selecting one.

The script checks the downloaded manifest, backs up any existing integration directory, installs the selected version under `custom_components/tuya_local`, and starts Home Assistant. Existing device configuration is left untouched. Home Assistant handles integration dependencies on setup.

### Option B — Manual installation using HACS

1. Open HACS. If Tuya Local is absent, open the three-dot menu → Custom repositories.
2. Add `https://github.com/make-all/tuya-local`, category Integration.
3. Select Tuya Local → Download. Choose a compatible version (2026.10.0 for the tested HA Core 2026.8.3).
4. Restart Home Assistant: `systemctl restart home-assistant`.

### Device setup — required after either installation method

1. In Home Assistant, open **Settings → Devices & services → Add integration**, search for **Tuya Local** (make-all), and select it.
2. In the **Configure your Tuya Local device** dialog, under **Setup choice**, select the first option, **SmartLife cloud-assisted device setup.**, and click **Next**. The three available options are:

   | Setup choice | When to use |
   |---|---|
   | SmartLife cloud-assisted device setup. | Recommended: retrieve device connection information using your Tuya Smart / Smart Life account. |
   | Manually provide device connection information. | Use when you already have the device ID, IP address and local key. |
   | SmartLife cloud-assisted device setup with fresh login. | Use if an existing cloud login is invalid or you need to authenticate again. |

3. Scan the displayed QR code using the Tuya Smart / Smart Life app and authorize access to your account. Do not reset or re-pair the socket.
4. In **Choose the device to add**, select the smart socket from **Choose device**. Set **Choose gateway** to **None** for a directly connected WiFi socket, then click **Next**.
5. In **Configure your Tuya Local device**, check the auto-filled Device ID, IP address or hostname, Local key and Protocol version. For the tested socket, the IP is `192.168.1.222` and the protocol is `3.5`. Leave **Poll only** unchecked and the sub-device field empty for this direct WiFi socket. Close the phone app and click **Submit**. Never share screenshots containing the local key.
6. If prompted, select Energy monitoring smartplug (`smartplugv2_energyv2`) and assign a name.
7. Open the resulting Tuya Local device page and test local ON/OFF using a lamp. Check the diagnostic readings for current, power and voltage. Download diagnostics if needed; redact keys before sharing. Look for DP 44 in cached_state. It was initially an empty string on this unit.

The terminal installer, QR authorization, device setup and local ON/OFF were successfully retested on DietPi on 2026-12-12.

QR authorization still requires user interaction. The installation script does not pair or reset devices.

The local key is stored in HA's `.storage/core.config_entries`. The script retrieves it automatically when available and does not print it; manual session credentials are also supported. Do not delete or re-pair the device in the app unnecessarily; re-pairing may change the key.

## 4. Prepare programming on DietPi

Disable any Tuya Cloud and Home Assistant timer automations for this socket. Close the Tuya phone app. Stop HA to avoid competing LAN connections (this temporarily stops all HA automations):

```bash
systemctl stop home-assistant
/opt/homeassistant/.venv/bin/python3 -c 'import tinytuya; print(tinytuya.__version__)'
ls -l /mnt/dietpi_userdata/homeassistant/.storage/core.config_entries
```

The HA Python check above is optional and useful for HA troubleshooting only. Inching now creates its own repository-local `.venv` and installs `requirements.txt` (TinyTuya 1.20.0) on first run. If venv creation fails on Debian/DietPi, install `python3-venv`. No HA installation is required if you already know the device ID, Local Key and protocol version. Never upload the HA config file or keys.

### Discover Tuya devices using Home Assistant's Python environment

After adding a device through Tuya Local, TinyTuya should be installed in the HA virtual environment. On DietPi, run as root:

```bash
systemctl stop home-assistant
/opt/homeassistant/.venv/bin/python3 -m tinytuya scan
systemctl start home-assistant
```

Stop HA first: it may already occupy a UDP discovery port, causing `OSError: [Errno 98] Address already in use`. Stopping HA temporarily stops all its automations. Restart it after scanning, including if scanning fails or is interrupted.

TinyTuya 1.20.0 scans UDP ports 6666, 6667 and 7000 for approximately 18 seconds. Discovery does not require a Local Key; the message `DEVICE KEY required to poll for status` is expected when no key is available and does not mean discovery failed.

Tested again on 2026-12-12:

| IP | Protocol | Product ID |
|---|---|---|
| 192.168.1.206 | 3.3 | keyjcr45yfptp7h7 |
| 192.168.1.222 | 3.5 | keykmm3rjyqy5r8p |
| 192.168.1.248 | 3.3 | keyjcr45yfptp7h7 |

If Python reports `No module named tinytuya`, complete Tuya Local setup or use the standalone scanner below. Router WAN blocking is not required for discovery.

### Home Assistant UDP and MAC fallback

A deployment-specific Home Assistant discovery sensor keeps UDP discovery as its first choice and uses a known device MAC to resolve an IP from the Linux neighbor table when UDP misses a device. The dashboard displays which source supplied the IP. This change is local to Home Assistant configuration and is not part of the standalone scanner code. See [Home Assistant Tuya discovery with MAC fallback and automatic IP recovery](docs/home-assistant-tuya-mac-fallback.md). The linked note also describes our separate Home Assistant IP recovery integration, and omits per-device MAC addresses, device IDs and private LAN addresses.

### Standalone scanner (without Home Assistant)

```bash
bash scanner/tuya_scanner.sh
```

The scanner creates its own virtual environment. See [scanner/README.md](scanner/README.md). If HA is running on the same host and occupies a discovery port, stop HA temporarily before scanning and restart it afterward. Do not publish generated snapshots or credentials.

## 5. Download and configure

The former `tuya_inching.sh` and `tuya_inching.py` are now named `tuya_set_local_delay.sh` and `tuya_set_local_delay.py`. The GitHub repository URL remains unchanged. The original DP44 programming logic is retained.

```bash
git clone https://github.com/gausus2/tuya-local-inching.git
cd tuya-local-inching
nano tuya_set_local_delay.sh
```

Editable defaults are near the top of the Bash script. The independent interpreter defaults to the repository's `.venv/bin/python` and can be overridden with `PYTHON` in the environment.

```bash
IP="192.168.1.222"
DELAY=30   # Seconds from ON to automatic OFF
CONFIG="${CONFIG:-/mnt/dietpi_userdata/homeassistant/.storage/core.config_entries}"
```

These defaults can be changed in Bash, but the interactive menu now asks for the IP and delay at runtime. Press Enter to accept the default. Bash passes the selected value to Python as `--seconds "$DELAY"`. No Python editing is needed. The script locates its Python helper relative to its own directory.

## 6. Interactive Bash menu

```bash
bash tuya_set_local_delay.sh
```

At startup, if Home Assistant is running, the tool asks `Stop Home Assistant? [n/Y]` (Enter defaults to Yes). This temporarily stops all HA automations. On exit, including Ctrl+C, it asks `Start Home Assistant again? [n/Y]` only if it stopped the service itself. It starts the service without changing its boot enablement. If HA was already stopped or absent, no restart is offered. The tool then discovers potential Tuya devices using the standalone scanner, with a live device count and elapsed seconds. Choose a device number, enter an IP manually, or press Enter for the default IP (192.168.1.222). Discovery does not prove DP44 support; the tool verifies DP1 and DP44 before programming. If discovery fails, manual IP entry remains available. If a matching Tuya Local entry exists, credentials are read automatically. Otherwise the script prompts once per session for Device ID, protocol version (default 3.5) and a hidden Local Key. Manual credentials are not saved to disk or passed as command-line arguments. The script does not retrieve new keys from Tuya Cloud. The script performs five ping attempts and displays a compact summary (replies, packet loss and average latency), then reads the actual relay and DP44 state over TCP. A failed ping is a warning because ICMP can be blocked even when TCP works.

Example menu after programming 30 seconds:

```text
=== TUYA SET LOCAL DELAY | 192.168.1.222 ===
Relay: OFF
Delay: ENABLED (30 seconds)
DP 44: 'AQAe'

1) Enable / change delay
2) Disable delay (normal ON/OFF)
3) Full device status
4) Refresh
0) Exit
Choose:
```

Choose 1, enter seconds (default 30), and confirm with y. Choose 2 and confirm with y to disable. The menu reads the actual device status again after each operation. An unknown DP44 format is explicitly shown as UNKNOWN, not as disabled. The relay must be OFF before writing. While ON, the menu shows a red blinking warning (terminal support required) and locks options 1 and 2. Switch the relay OFF and select Refresh to unlock them. The Python helper also checks the relay state immediately before programming. Use a lamp to verify actual timing. The 16-bit range is 1–65535 seconds; device limits may be lower.

Non-interactive commands remain available and use the IP and delay defaults in the Bash file:

```bash
bash tuya_set_local_delay.sh status
bash tuya_set_local_delay.sh set
bash tuya_set_local_delay.sh disable
```

Update an existing clone using `git pull --ff-only`. The old no-argument command now opens the menu instead of writing automatically. Disable was confirmed by readback (AAAB) and physical normal ON/OFF testing. The interactive menu was tested successfully: IP prompt, ping, disabled status, 10-second programming, readback AQAK, enabled status and actual automatic OFF after 10 seconds.

## 7. DP 44 encoding

Three bytes: enable/channel byte (01 for the tested single channel), followed by big-endian 16-bit seconds, encoded in Base64.

| Duration | Hex | Base64 |
|---|---|---|
| 5 s | 01 00 05 | AQAF |
| 10 s | 01 00 0A | AQAK |
| 30 s | 01 00 1E | AQAe |
| 60 s | 01 00 3C | AQA8 |
| Disable (candidate) | 00 00 01 | AAAB |

The field supports 1–65535 seconds, but actual firmware limits may be lower. DP 9 is the ordinary countdown; DP 44 is the reusable inching setting. This is **automatic OFF after ON**, not delayed OFF after an OFF button press. Other models may use different formats.

## 8. Offline verification

On DD-WRT, for this socket only, with the appropriate IP:

```bash
iptables -I FORWARD 1 -s 192.168.1.222 -j DROP
iptables -vnL FORWARD --line-numbers
tcpdump -ni any host 192.168.1.222
```

This blocks forwarded IPv4 traffic, not necessarily IPv6 or local DNS. Local TCP 6668 remains available on the same LAN. Do not block the entire network.

1. With HA stopped, switch ON with the RF remote. Confirm the lamp goes OFF after DELAY seconds. Repeat.
2. Disable the socket's WiFi network and repeat.
3. Unplug the socket, reconnect it without WiFi and repeat to verify persistence. The tested initial state was ON; consider setting it OFF separately before power cycling.
4. Restore WiFi when needed for programming. Remove the temporary firewall rule if desired:

```bash
iptables -D FORWARD -s 192.168.1.222 -j DROP
```

Restart Home Assistant when finished:

```bash
systemctl start home-assistant
```

Leave the old HA timer automation disabled to avoid interfering with the device timer.

## 9. Confirmed results — 2026-12-08 and 2026-12-12

| Test | Result |
|---|---|
| Tuya Local setup without developer account | Passed |
| Local TCP 6668 communication with cloud blocked | Passed |
| RF ON/OFF without HA | Passed |
| Direct TinyTuya status, DP 44 initially empty | Passed |
| Write AQAe and readback | Passed |
| Automatic OFF after RF ON, HA stopped, IPv4 blocked | Passed (30 seconds configured) |
| Independent local delay environment, relay warning and 10-second physical auto OFF (2026-12-12) | Passed |
| Original Bash wrapper | Passed — disable command and DP44 readback |
| Interactive Bash menu | Passed — IP prompt, ping, status and 10-second programming |
| Disable inching | Passed — AAAB write/readback and physical normal ON/OFF |
| DP 44 operation without WiFi | Passed — RF ON followed by automatic OFF after 30 seconds |
| DP 44 persistence after power loss | Passed — unplugged for 30 seconds, reconnected with WiFi disabled, automatic OFF still works |

### Standalone operation confirmed

On 2026-12-08, the socket was tested with WiFi disabled and Home Assistant stopped. The 433 MHz remote activated the socket and the relay automatically switched OFF after 30 seconds. The socket was then unplugged for 30 seconds and reconnected with WiFi still disabled. The automatic OFF function continued to work, confirming that the DP 44 setting survives power loss. Once programmed, this tested socket needs only mains power and the paired RF remote. No WiFi, internet, phone app or Home Assistant is required for normal timed operation.

The standalone scanner's Identify device (ON/OFF) feature was verified on 2026-12-12 with HA stopped, automatically retrieving the existing Local Key and reading back ON and OFF states. The original 30-second programming, normal ON/OFF after disabling, and the interactive Bash menu with 10-second programming are verified on the physical socket. The 30-second setting also survived power loss without WiFi. Other device models and durations are not yet verified.

## References

- [Tuya Local device profile](https://github.com/make-all/tuya-local/blob/2026.10.0/custom_components/tuya_local/devices/smartplugv2_energyv2.yaml)
- [Similar 433 MHz device, issue #947](https://github.com/make-all/tuya-local/issues/947)
- [TinyTuya](https://github.com/jasonacox/tinytuya)

Use only on devices you own, with a harmless test load. Not a safety-rated timer.

## Read-only device explorer

Run `bash tuya_explorer.sh` with Home Assistant stopped and the phone app closed. Accept the default IP or enter a different configured Tuya Local device. The menu provides reported DP status, experimental additional DP queries (1–140), live timestamped unsolicited reports, and device information without displaying credentials. Press Ctrl+C to end monitoring. Try single, double and triple RF presses, long presses, and the physical socket button. Compare reported DP changes. No control writes are sent. DP queries may be ignored by protocol 3.5; missing DPs and missed rapid transitions are not proof of absence. This tool cannot create custom firmware rules or prove that RF double-click events are supported. The local delay programming tool is separate from Explorer. Explorer was tested on physical hardware on 2026-12-08. Explorer still uses the HA Python environment; the independent Inching environment does not change Explorer.
