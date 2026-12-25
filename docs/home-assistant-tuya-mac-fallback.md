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

Per-device MAC values are stored only in the local Home Assistant configuration and are intentionally omitted from this public repository documentation. Device IDs and private LAN addresses are omitted as well.

The Linux neighbor table contains entries learned from recent network traffic. Entries can age or be absent when a device is offline, isolated on another network, or has not communicated with the HA host. The MAC lookup is a fallback based on the neighbor table, not a guarantee that an offline device can be located.

## Verification

At the time of verification, four active Tuya devices had usable IP results. Two were found through UDP and two through the MAC lookup. One known device was offline and had no current neighbor-table entry, so it correctly remained `Ikke funnet`.

The standalone repository scanner has a related but different feature. It can display a MAC address for a discovered IP using the Linux neighbor cache. This Home Assistant fallback uses the known MAC in the opposite direction to recover an IP when UDP discovery misses a device.
