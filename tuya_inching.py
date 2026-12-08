#!/usr/bin/env python3
"""Configure the tested Tuya DP44 inching format over LAN."""
import argparse
import base64
import json
import time
from pathlib import Path
import tinytuya


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ip', required=True, help='Smartplug LAN IP')
    p.add_argument('--config', type=Path, default=Path('/mnt/dietpi_userdata/homeassistant/.storage/core.config_entries'))
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--status', action='store_true')
    mode.add_argument('--summary', action='store_true')
    mode.add_argument('--seconds', type=int, help='Auto OFF after ON (1–65535 seconds; device limits may vary)')
    mode.add_argument('--disable', action='store_true')
    args = p.parse_args()
    if args.seconds is not None and not 1 <= args.seconds <= 65535:
        p.error('--seconds must be between 1 and 65535')
    entries = json.loads(args.config.read_text())['data']['entries']
    matches = [e['data'] for e in entries if e.get('domain') == 'tuya_local' and e.get('data', {}).get('host') == args.ip]
    if len(matches) != 1:
        raise SystemExit('Expected exactly one matching Tuya Local device')
    data = matches[0]
    device = tinytuya.OutletDevice(data['device_id'], args.ip, data['local_key'])
    device.set_version(float(data.get('protocol_version', 3.5)))
    device.set_socketTimeout(5)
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
