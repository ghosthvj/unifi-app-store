#!/usr/bin/env python3
"""Opt-in local DNS for the userspace subnet router. Never change the OS resolver."""
from __future__ import annotations

import grp
import ipaddress as ip
import json
import os
import re
from pathlib import Path
import shlex
import subprocess as sp
import sys
import tempfile
import time

if __package__:
    from . import lan, ts_options
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lan
    import ts_options

D = Path('/data/ucg-fiber')
FILE = D / 'tsdns.json'
TAG = 'ucgf-tsdns-v1'
GID = 60441
SETPRIV = '/usr/bin/setpriv'
CHAIN = 'OUTPUT'
PROTOS = ('udp', 'tcp')
ERRORS = (OSError, ValueError, RuntimeError, TypeError, KeyError, sp.SubprocessError)
require = lan.require


def group_free(except_pid=0):
    """Use a numeric primary GID only for this daemon, without creating accounts."""
    try:
        grp.getgrgid(GID)
    except KeyError:
        pass
    else:
        raise ValueError('This system already uses the service group.')
    for f in Path('/proc').glob('[0-9]*/status'):
        if int(f.parent.name) in (except_pid, os.getpid()):
            continue
        try:
            status = f.read_bytes().splitlines()
        except (FileNotFoundError, ProcessLookupError):
            continue
        for line in status:
            if line.startswith((b'Gid:', b'Groups:')):
                require(str(GID).encode() not in line.split()[1:],
                        'Another process already uses the service group.')


def config(address, port):
    require(isinstance(address, str) and '/' in address,
            'Missing management address and prefix.')
    a = ip.IPv4Interface(address)
    require(a.network.prefixlen in range(16, 31) and
            any(a.network.subnet_of(p) for p in lan.PRIVATE) and
            a.ip not in (a.network.network_address, a.network.broadcast_address),
            'The management address is outside the supported private LANs.')
    require(type(port) is int and 1024 <= port <= 65535, 'Unsupported AdGuard port.')
    return dict(tag=TAG, address=str(a), port=port, gid=GID)


def read():
    require(FILE.is_file() and not FILE.is_symlink(), 'Missing remote DNS settings.')
    obj = json.loads(FILE.read_text())
    require(isinstance(obj, dict) and type(obj.get('gid')) is int and
            obj == config(obj.get('address'), obj.get('port')),
            'Unexpected remote DNS settings.')
    return obj


def settings():
    """Validate the installed listener, independently of local port 53 rules."""
    for name in ('address', 'ports.conf', 'enabled'):
        p = D / name
        require(p.is_file() and not p.is_symlink(), 'Check the AdGuard Home installation.')
    require(not (D / 'scope').exists() and not (D / 'site-dns').exists(),
            'DNS settings require manual review.')
    ports = (D / 'ports.conf').read_text().split()
    require(len(ports) == 3, 'Incomplete port configuration.')
    record = config((D / 'address').read_text().strip(), int(ports[0]))
    # Tailscale originates a local query. It never uses the LAN ingress
    # redirect. Rebuild only the management row from the installation
    # allowlist and current UniFi interfaces, even when LAN DNS is paused.
    network = ip.IPv4Interface(record['address']).network
    allow = D / 'allowed-dns'
    if allow.exists() or allow.is_symlink():
        require(allow.is_file() and not allow.is_symlink() and
                str(network) in allow.read_text().split(),
                'AdGuard must allow the management subnet for remote DNS.')
    row, = lan.plan([record['address'] + '=' + str(network)])
    require(row['zone'] != 'UBIOS_GUEST_LOCAL_USER',
            'Remote DNS requires a non-guest management LAN.')
    return record, row


def action(obj, proto):
    require(proto in PROTOS, 'Unknown protocol.')
    addr = str(ip.IPv4Interface(obj['address']).ip)
    # The kernel sees a new local connection from tailscaled, not LAN ingress.
    # Require both its root UID and its dedicated primary GID, plus loopback
    # egress and the exact LAN address at both ends.
    return ('nat', CHAIN, ['-o', 'lo', '-s', addr + '/32', '-d', addr + '/32',
                           '-p', proto, '--dport', '53', '-m', 'owner',
                           '--uid-owner', '0', '--gid-owner', str(GID),
                           '-j', 'DNAT',
                           '--to-destination', f"{addr}:{obj['port']}"])


def validate_output(lines):
    rules = [shlex.split(s) for s in lines.splitlines() if s.startswith('-A ')]
    require(rules and rules[0][:2] == ['-A', CHAIN] and
            rules[0][-2:] == ['-j', 'UBIOS_OUTPUT_JUMP'] and
            (len(rules[0]) == 4 or (len(rules[0]) == 8 and
             rules[0][2:5] == ['-m', 'comment', '--comment'] and rules[0][5] != TAG)) and
            len(rules) <= 3 and all(len(r) >= 4 and r[:2] == ['-A', CHAIN] and
            r[-2] == '-j' and re.fullmatch(r'UCGF_TS_[0-9a-f]{16}', r[-1])
            for r in rules[1:]),
            'Unrecognized UniFi NAT output chain. Existing rules left intact.')
    return len(rules) - 1


def daemon_pid():
    state = lan.command('systemctl', 'show', '-p', 'MainPID', '-p', 'ActiveState',
                        'ucgf-tailscale.service')
    props = dict(s.split('=', 1) for s in state.splitlines() if '=' in s)
    pid = int(props.get('MainPID', '0'))
    require(pid > 1 and props.get('ActiveState') == 'active', 'Tailscale is not running yet.')
    return pid


def identity(pid):
    fields = dict(line.split(':', 1) for line in
                  Path(f'/proc/{pid}/status').read_text().splitlines() if ':' in line)
    require(fields.get('Name', '').strip() == 'tailscaled' and
            fields.get('Uid', '').split() == ['0'] * 4 and
            fields.get('Gid', '').split() == [str(GID)] * 4 and
            all(int(fields.get(field, '1'), 16) == 0 for field in ('CapEff', 'CapPrm', 'CapBnd')) and
            fields.get('NoNewPrivs', '').strip() == '1',
            'Could not verify the dedicated Tailscale group.')


def routed(record):
    prefs = ts_options.info()
    addr = ip.IPv4Interface(record['address'])
    return (prefs['state'] == 'Running' and prefs['incoming'] and prefs['protected'] and
            str(addr.network) in prefs['subnets'])


def check_route(record):
    require(routed(record),
            'Link Tailscale and advertise the management LAN with safeguards enabled.')


def healthy(obj, row):
    gateway = str(ip.IPv4Interface(obj['address']).ip)
    lan.command('systemctl', 'is-active', '--quiet', 'ucgf-adguard.service')
    for proto in PROTOS:
        # Keep the UniFi policy check, without requiring a local redirect.
        lan.privilege(row['zone'], proto)
        lan.probe(gateway, obj['port'], proto == 'tcp')


def ensure(obj, apply=False):
    count = validate_output(lan.ipt('nat', '-S', CHAIN))
    rules = [action(obj, proto) for proto in PROTOS]
    active = [lan.exists(r) for r in rules]
    require(sum(active) == count, 'Duplicate or unrelated output rule.')
    if apply:
        for exists, rule in zip(active, rules):
            if not exists:
                lan.ensure(rule)
        if not all(active):
            ensure(obj)
    else:
        require(all(active), 'Remote DNS requires both expected rules.')


def clear(obj):
    errors = []
    for proto in PROTOS:
        try:
            lan.remove(action(obj, proto))
        except ERRORS as exc:
            errors.append(str(exc))
    require(not errors, 'Could not remove all remote DNS rules.')


def prepare():
    require(not FILE.exists() and not FILE.is_symlink(), 'Remote DNS is already set up.')
    obj, row = settings()
    check_route(obj)
    group_free()
    require(os.access(SETPRIV, os.X_OK), 'Missing setpriv for service group isolation.')
    lan.command(SETPRIV, '--regid', str(GID), '--clear-groups', '--bounding-set=-all', '/usr/bin/true')
    require(validate_output(lan.ipt('nat', '-S', CHAIN)) == 0,
            'Rules already exist with the remote DNS tag.')
    state = lan.inventory('nat')
    for proto in PROTOS:
        lan.reserve(action(obj, proto), state)
    healthy(obj, row)
    # Reserve the exact pair before starting the service so cleanup is always possible.
    with tempfile.NamedTemporaryFile(mode='w', dir=D, delete=False) as f:
        json.dump(obj, f)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.link(f.name, FILE)
    finally:
        Path(f.name).unlink(missing_ok=True)
    print('DNS over Tailscale · only queries to', ip.IPv4Interface(obj['address']).ip, 'on port 53.')


def reconcile(obj, apply, scan):
    current, row = settings()
    require(current == obj, 'Management LAN settings have changed.')
    pid = daemon_pid()
    identity(pid)
    if scan:
        group_free(pid)
    check_route(obj)
    healthy(obj, row)
    ensure(obj, apply)


def watch():
    obj = read()
    previous = None
    scan_at = 0
    while FILE.exists():
        try:
            require(read() == obj, 'Remote DNS settings have changed.')
            scan = time.monotonic() >= scan_at
            reconcile(obj, True, scan)
            if scan:
                scan_at = time.monotonic() + 120
            if previous != '':
                print('DNS filtering over Tailscale enabled.', flush=True)
            previous = ''
        except ERRORS as exc:
            clear(obj)
            if str(exc) != previous:
                print('Remote DNS redirection inactive ·', str(exc), flush=True)
            previous = str(exc)
        time.sleep(5 if previous else 15)


def main(action_name):
    os.umask(0o077)
    if action_name == 'prepare':
        prepare()
    elif action_name == 'verify':
        reconcile(read(), False, True)
        print('DNS over Tailscale · group, filtering and UDP and TCP rules verified.')
    elif action_name == 'clear':
        if FILE.exists() or FILE.is_symlink():
            clear(read())
    elif action_name == 'watch':
        watch()
    elif action_name == 'check-group':
        group_free()
    elif action_name == 'identity':
        identity(daemon_pid())
    elif action_name == 'routed':
        print('yes' if routed(read()) else 'no')
    elif action_name == 'unit':
        read()
        unit = (D / 'current/tailscale.service').read_text()
        start = 'ExecStart=/data/ucg-fiber/current/tailscaled '
        post = 'ExecStartPost=/data/ucg-fiber/current/manage ts-policy\n'
        caps = 'CapabilityBoundingSet=\n'
        require(unit.count('[Service]\n') == 1 and '\nGroup=' not in unit and
                unit.count(start) == unit.count(post) == unit.count(caps) == 1
                and 'NoNewPrivileges=yes\n' in unit,
                'Unrecognized Tailscale unit.')
        # A numeric Group= without a local group entry fails on some systemd
        # releases. Give only the launcher the two capabilities needed to set
        # its GID and drop the entire capability bounding set before exec.
        unit = unit.replace(caps, 'CapabilityBoundingSet=CAP_SETGID CAP_SETPCAP\n')
        unit = unit.replace(start, f'ExecStart={SETPRIV} --regid {GID} --clear-groups --bounding-set=-all ' + start.split('=', 1)[1])
        unit = unit.replace(post, f'ExecStartPost={SETPRIV} --bounding-set=-all ' + post.split('=', 1)[1])
        print(unit, end='')
    else:
        raise ValueError('Unknown action.')


if __name__ == '__main__':
    try:
        main(*sys.argv[1:])
    except ERRORS as exc:
        sys.exit('DNS over Tailscale · ' + (str(exc) if isinstance(exc, ValueError) and
                 not isinstance(exc, json.JSONDecodeError) else 'Check service status.'))
