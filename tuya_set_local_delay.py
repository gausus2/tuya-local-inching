#!/usr/bin/env python3
"""Configure the tested Tuya DP44 inching format over LAN."""
import argparse
import base64
import json
import sys
import getpass
import time
from pathlib import Path
import tinytuya
from scanner.tuya_scanner import identify_relay


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ip', required=True, help='Smartplug LAN IP')
    p.add_argument('--config', type=Path, default=Path('/mnt/dietpi_userdata/homeassistant/.storage/core.config_entries'))
    p.add_argument('--manual-stdin', action='store_true', help='Read device ID, protocol and local key from a private stdin pipe')
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--status', action='store_true')
    mode.add_argument('--summary', action='store_true')
    mode.add_argument('--identify', action='store_true')
    mode.add_argument('--seconds', type=int, help='Auto OFF after ON (1–65535 seconds; device limits may vary)')
    mode.add_argument('--disable', action='store_true')
    args = p.parse_args()
    if args.seconds is not None and not 1 <= args.seconds <= 65535:
        p.error('--seconds must be between 1 and 65535')
    if args.manual_stdin:
        device_id = sys.stdin.readline().rstrip("\n")
        version = sys.stdin.readline().strip()
        key = sys.stdin.readline().rstrip("\n")
    else:
        try:
            entries = json.loads(args.config.read_text())['data']['entries']
            matches = [e['data'] for e in entries if e.get('domain') == 'tuya_local' and e.get('data', {}).get('host') == args.ip]
        except (OSError, ValueError, KeyError):
            matches = []
        if len(matches) == 1 and matches[0].get('device_id') and matches[0].get('local_key'):
            data = matches[0]
            device_id, key = data['device_id'], data['local_key']
            version = data.get('protocol_version') or 3.5
        elif sys.stdin.isatty():
            device_id = input('Device ID: ').strip()
            version = input('Protocol version [3.5]: ').strip() or '3.5'
            key = getpass.getpass('Local Key (hidden, not saved): ')
        else:
            raise SystemExit('No matching Tuya Local credentials; manual input requires a terminal.')
    if not device_id or not key or str(version) not in ('3.3', '3.4', '3.5'):
        raise SystemExit('Invalid device credentials or protocol version.')
    device = tinytuya.OutletDevice(device_id, args.ip, key)
    device.set_version(float(version))
    device.set_socketTimeout(5)
    if args.identify:
        # Manual credentials may arrive via stdin, so read commands from the terminal.
        with open('/dev/tty', 'r') as terminal:
            identify_relay(device, args.ip, terminal=terminal)
        return
    def read():
        result = device.status()
        dps = result.get('dps', {})
        if '44' not in dps or type(dps.get('1')) is not bool:
            raise SystemExit('ERROR: Cannot verify DP 1 and DP 44')
        return dps
    dps = read()
    if args.summary:
        print('Relay:', 'ON' if dps['1'] else 'OFF')
        value = dps['44']
        if value == '':
            print('Delay: DISABLED / not configured')
        else:
            try:
                raw = base64.b64decode(value, validate=True)
                if len(raw) != 3 or raw[0] not in (0, 1):
                    raise ValueError('Unknown encoding')
                seconds = int.from_bytes(raw[1:], 'big')
                if raw[0] == 1 and seconds > 0:
                    print(f'Delay: ENABLED ({seconds} seconds)')
                elif raw[0] == 0:
                    print('Delay: DISABLED')
                else:
                    print('Delay: UNKNOWN (zero enabled duration)')
            except (ValueError, TypeError):
                print('Delay: UNKNOWN (unsupported DP44 format)')
        print('DP 44:', repr(value))
        return
    print('Current DP 44:', repr(dps['44']))
    if args.status:
        print(json.dumps(dps, indent=2))
        return
    if dps['1'] is not False:
        raise SystemExit('ERROR: Turn the outlet OFF before programming')
    raw = bytes([0, 0, 1]) if args.disable else bytes([1]) + args.seconds.to_bytes(2, 'big')
    value = base64.b64encode(raw).decode('ascii')
    print('Requested DP 44:', value)
    device.set_value(44, value)
    time.sleep(2)
    actual = read()['44']
    if actual != value:
        raise SystemExit(f'ERROR: Readback mismatch: {actual!r}; check device before retrying')
    print('Verified DP 44:', actual)
    print('Test the actual relay with a lamp; readback alone does not prove timing.')


if __name__ == '__main__':
    main()
