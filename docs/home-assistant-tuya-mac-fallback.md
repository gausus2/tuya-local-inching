# Home Assistant Tuya discovery with MAC fallback

This note describes a deployment-specific change in Home Assistant. It is not a change to the repository's standalone TinyTuya scanner.

## Discovery flow

The existing Home Assistant command-line sensor still runs TinyTuya UDP discovery first. Device IDs and names are read from Home Assistant's device registry.

For a known Tuya device, the sensor also reads the Linux IPv4 neighbor table with `ip -4 neigh show`. A local mapping from Tuya device ID to that device's MAC address is used to look up the current IP in the neighbor table.

The selected IP follows this order:

1. Use the IP returned by TinyTuya UDP discovery.
2. If UDP did not return an IP, use the IP matching the known MAC in the neighbor table.
3. If neither source has an IP, report `Ikke funnet`.

The sensor adds an `ip_source` field to each device:

- `udp` means TinyTuya discovery returned the IP.
- `mac` means the IP came from the MAC-to-IP neighbor-table lookup.
- `none` means neither lookup returned an IP.

No fixed IP addresses are used for this fallback.

## Dashboard changes

The discovery card reads each device's IP and `ip_source` from the sensor attributes. It labels results as UDP discovery or MAC lookup and no longer keeps a separate static IP fallback list.

The T20A device card also reads its IP from the discovery sensor by matching the Tuya device ID. This keeps its displayed IP aligned with the discovery result.

The existing manual scan button still requests an update of the discovery sensor. The command-line entities can be reloaded from Home Assistant's YAML tools after a configuration change, so a full Home Assistant restart is not required for this sensor.

## MAC addresses and privacy

A MAC address identifies a network interface on the local network. DHCP can assign a different IP later, so looking up the current IP by MAC can be more useful than storing a fixed IP.

Per-device MAC values are stored only in the local Home Assistant configuration and are intentionally omitted from this note. Device IDs and private LAN addresses are omitted from this note as well.

The Linux neighbor table contains entries learned from recent network traffic. Entries can age or be absent when a device is offline, isolated on another network, or has not communicated with the HA host. The MAC lookup is a fallback based on the neighbor table, not a guarantee that an offline device can be located.

## Verification

At the time of verification, four active Tuya devices had usable IP results. Two were found through UDP and two through the MAC lookup. One known device was offline and had no current neighbor-table entry, so it correctly remained `Ikke funnet`.

The standalone repository scanner has a related but different feature. It can display a MAC address for a discovered IP using the Linux neighbor cache. This Home Assistant fallback uses the known MAC in the opposite direction to recover an IP when UDP discovery misses a device.

## Automatic IP recovery in Home Assistant — 2026-12-28

Discovery can locate a device after a DHCP address change while Tuya Local still has the old address in its configuration. This occurred with the tested delay socket. Changing the configured host manually restored control; the `Auto` host setting did not work in this test.

Tuya Local 2026.10.0 temporarily disables its background IP-update sweep (see [upstream source](https://github.com/make-all/tuya-local/blob/2026.10.0/custom_components/tuya_local/discovery.py#L101-L114)). We implemented a separate Home Assistant custom integration (Tuya IP Sync 1.0.0) using the existing discovery sensor:

- Check Tuya Local availability every 30 seconds and request discovery after at least 60 seconds offline.
- Match the new IP to the existing Tuya device ID and reject ambiguous results.
- Require a successful encrypted status read using the existing local key and protocol before updating the configured address.
- Update the Home Assistant config entry through its API and reload only the affected device. Retry no more frequently than every five minutes per device.

This allows dynamic DHCP without changing the standalone inching tools, device settings or Tuya Local source files. Installation, simulated IP-change tests and Home Assistant startup were verified on DietPi. All four active devices were available after startup. A real automatic recovery following a new DHCP lease remains to be verified.
