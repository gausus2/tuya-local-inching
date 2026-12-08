# Tuya Local Inching (DP 44)

Configure a Tuya WiFi / 433 MHz smart socket to automatically switch OFF after being switched ON. The countdown runs inside the device, rather than in Home Assistant or Tuya Cloud. No firmware flashing is needed.

## Confirmed test — 2026-12-08

AliExpress WiFi/Bluetooth/433 MHz energy-monitoring socket; Tuya protocol 3.5, TCP 6668. DietPi Home Assistant Core 2026.8.3, make-all/tuya-local 2026.10.0, profile `smartplugv2_energyv2`, TinyTuya 1.20.0. DP 44 originally returned an empty string. Writing `AQAe` returned an acknowledgement and identical readback. A lamp switched on with the RF remote then switched off automatically, with Home Assistant stopped and outbound IPv4 blocked. Complete WiFi-free operation and persistence after power loss remain to be tested. This is **inching**, not delayed OFF following an OFF button press.

## Setup

1. Pair the socket in Tuya Smart or Smart Life (fast blinking EZ mode worked on the tested unit).
2. Install [Tuya Local by make-all](https://github.com/make-all/tuya-local) via HACS. Select a release compatible with Home Assistant. Add integration, choose SmartLife cloud-assisted setup, authenticate in the app, select the socket and no gateway. The local key is retrieved automatically. The tested profile was `smartplugv2_energyv2`.
3. Reserve the device IP in DHCP. Disable cloud and HA automations for this socket, close the phone app, and stop Home Assistant to avoid competing local connections. On DietPi: `systemctl stop home-assistant`.
4. Test with a lamp only. Do not test on a router, heater or critical equipment. Turn the socket OFF before writing settings.

## Usage on DietPi

The script reads the existing Tuya Local entry from the HA configuration without printing credentials. Run with an account allowed to read that file. Never upload the configuration file or local key. Replace the example IP with your device IP.

```sh
/opt/homeassistant/.venv/bin/python3 tuya_inching.py --ip 192.168.1.222 --status
/opt/homeassistant/.venv/bin/python3 tuya_inching.py --ip 192.168.1.222 --seconds 30
/opt/homeassistant/.venv/bin/python3 tuya_inching.py --ip 192.168.1.222 --seconds 5
/opt/homeassistant/.venv/bin/python3 tuya_inching.py --ip 192.168.1.222 --disable
```

Use `--config /path/to/.storage/core.config_entries` for a different HA installation. The script requires TinyTuya (tested version 1.20.0). The 16-bit time field allows 1–65535 seconds, but actual firmware limits may be lower. Only the 30-second encoding has been verified on the device; disable and other durations require physical testing. The script refuses to write if the relay is ON or DP44 is absent; it verifies readback after writing. No automatic rollback is attempted.

## Encoding

DP 44 is a Base64 string encoding three bytes: enable/channel byte (01 for the tested single channel), then a big-endian 16-bit duration in seconds.

| Duration | Hex | Base64 |
|---|---|---|
| 5 s | 01 00 05 | AQAF |
| 10 s | 01 00 0A | AQAK |
| 30 s | 01 00 1E | AQAe |
| 60 s | 01 00 3C | AQA8 |
| Disable (candidate) | 00 00 01 | AAAB |

DP 9 is the ordinary countdown, not necessarily a reusable rule. Other models may use different DP numbers or formats.

## Offline verification

On DD-WRT, for the test device only (replace IP as needed):

```sh
iptables -I FORWARD 1 -s 192.168.1.222 -j DROP
iptables -vnL FORWARD --line-numbers
```

This blocks forwarded IPv4 traffic from the socket, not all possible IPv6 or local DNS traffic. Test RF activation repeatedly. Disable WiFi and repeat, then unplug/reconnect the socket and repeat without WiFi. Be aware that the tested device's initial state was ON; consider setting it to OFF separately before power-cycle testing. Remove the temporary firewall rule if desired:

```sh
iptables -D FORWARD -s 192.168.1.222 -j DROP
```

Restart HA if needed: `systemctl start home-assistant`. Leave the old HA timer automation disabled to avoid interference.

## References

- [Tuya Local device profile](https://github.com/make-all/tuya-local/blob/2026.10.0/custom_components/tuya_local/devices/smartplugv2_energyv2.yaml)
- [Similar 433 MHz device, issue #947](https://github.com/make-all/tuya-local/issues/947)
- [TinyTuya](https://github.com/jasonacox/tinytuya)

Use only on devices you own and test with a harmless load. This is not a safety-rated timer.
