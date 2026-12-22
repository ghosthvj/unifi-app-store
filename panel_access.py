"""Panel HTTPS. La política no se comparte con el ámbito del DNS."""
from __future__ import annotations

import hashlib
import ipaddress as ip
import os
from pathlib import Path
import re
import socket
import subprocess as sp
import sys
import tempfile
import time

from compat import lan, source

D = Path('/data/ucg-fiber')
UNIT = 'ucgf-panel.service'
GUEST = 'UBIOS_GUEST_LOCAL_USER'


def available(facts):
    """Solo interfaces de LAN locales, inequívocas y sin solapamientos."""
    result = []
    for address, devices in facts.addresses.items():
        a = lan(address)
        if len(devices) != 1:
            continue
        dev = devices[0]
        if not re.fullmatch(r'UBIOS_(?:LAN|CUSTOM[0-9]+)_LOCAL_USER', facts.zones.get(dev) or ''):
            continue
        if any(other != address and (dev in ds or lan(other).network.overlaps(a.network))
               for other, ds in facts.addresses.items()):
            continue
        result.append(a)
    return result


def selection(raw, networks):
    """Numbers denote entire detected networks. IPs denote individual clients."""
    entries = raw.split(',')
    if len(entries) > 64:
        raise ValueError('Elige hasta 64 equipos o redes')
    result = []
    for item in entries:
        item = item.strip()
        if item.isascii() and item.isdecimal():
            if item not in {str(i + 1) for i in range(len(networks))}:
                raise ValueError('Ese número de red no aparece en la lista')
            item = str(networks[int(item) - 1].network)
        try:
            n = ip.IPv4Network(item, strict=True)
        except ValueError:
            raise ValueError('Escribe números de red o direcciones IPv4 separados por comas') from None
        candidates = [a for a in networks if n.subnet_of(a.network)]
        if len(candidates) != 1:
            raise ValueError(f'{item} no pertenece a una LAN de administración disponible')
        source(str(n), candidates[0])
        if any(prev.overlaps(n) for prev in result):
            raise ValueError(f'{item} ya está incluido o se solapa con otra selección')
        result.append(n)
    return result


def encode(facts, primary, values):
    networks = available(facts)
    if primary not in networks:
        raise ValueError('La LAN de gestión no está disponible o se solapa con otra red')
    rows = []
    devs = {facts.addresses[str(primary)][0]}
    for n in selection(values, networks):
        a = next(a for a in networks if n.subnet_of(a.network))
        dev = facts.addresses[str(a)][0]
        devs.add(dev)
        rows.append((dev, a, n))
    if len(devs) > 16:
        raise ValueError('Máximo de 16 interfaces contando la de gestión')
    if len(rows) == 1 and rows[0][1] == primary:
        return str(rows[0][2])  # formato compatible con el gestor anterior
    return ','.join(f'{dev}@{a}@{n}' for dev, a, n in rows)


def origins(policy):
    return ','.join(row.split('@')[-1] for row in policy.split(','))


def describe(policy):
    return ', '.join(n.removesuffix('/32') for n in origins(policy).split(','))


def read_config():
    f = D/'panel.conf'
    if f.is_symlink() or not f.is_file() or f.stat().st_size > 8192:
        raise ValueError('Falta el panel HTTPS administrado')
    raw = f.read_bytes()
    addr, policy = raw.decode('ascii').split()
    return lan(addr), policy, hashlib.sha256(raw).hexdigest()


def validate_live(primary, policy):
    from compat import Facts
    raw = sp.check_output([str(D/'current/manage'), 'panel-inventory'], text=True, timeout=12)
    facts = Facts.parse(raw)
    if encode(facts, primary, origins(policy)) != policy:
        raise ValueError('Las redes han cambiado. Revisa el acceso al panel desde el menú.')
    return facts.addresses[str(primary)][0]


def save(primary, policy):
    with tempfile.NamedTemporaryFile(dir=D, delete=False) as tmp:
        tmp.write(f'{primary} {policy}\n'.encode('ascii'))
        tmp.flush()
        os.fsync(tmp.fileno())
    try:
        os.replace(tmp.name, D/'panel.conf')
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def restart():
    sp.run(['systemctl', 'restart', UNIT], check=True, timeout=42)
    # Type=simple can be active while the launcher is still binding sockets.
    for _ in range(50):
        pid = sp.check_output(['systemctl', 'show', '-p', 'MainPID', '--value', UNIT],
                              text=True, timeout=5).strip()
        if pid == '0':
            break
        try:
            if Path('/proc', pid, 'exe').samefile(D/'current/ucg-helper'):
                time.sleep(.35)
                if Path('/proc', pid, 'exe').samefile(D/'current/ucg-helper'):
                    return
        except FileNotFoundError:
            pass
        time.sleep(.1)
    raise ValueError('El servicio HTTPS no ha arrancado correctamente')


def change(digest, policy):
    primary, old, current = read_config()
    if current != digest:
        raise ValueError('El acceso cambió desde que abriste el menú. Vuelve a elegir.')
    validate_live(primary, policy)
    if old == policy:
        return
    try:
        save(primary, policy)
        restart()
    except (Exception, KeyboardInterrupt):
        save(primary, old)
        print('Se ha restaurado la configuración anterior del panel.', file=sys.stderr)
        restart()
        raise


def listeners(primary, policy, dev, address):
    """Un socket por interfaz, siempre en la IP original del certificado."""
    groups = {dev: []}
    for record in policy.split(','):
        if '@' in record:
            device, addr, net = record.split('@')
            if (device == dev) != (lan(addr) == primary):
                raise ValueError('Interfaz de gestión incorrecta')
        else:
            device, addr, net = dev, str(primary), record
        groups.setdefault(device, []).append(source(net, lan(addr)))
    sockets = [socket.socket(fileno=3)]
    first = sockets[0]
    if first.getsockname() != address or first.getsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, 32).rstrip(b'\0') != dev.encode():
        raise ValueError('El socket no pertenece a la interfaz de gestión')
    for device in list(groups)[1:]:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sockets.append(sock)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, device.encode() + b'\0')
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(address)
        sock.listen(128)
    return sockets, ';'.join(','.join(nets) or '-' for nets in groups.values())


def serve(endpoint, dev, cert, key):
    if os.environ.get('LISTEN_PID') != str(os.getpid()) or os.environ.get('LISTEN_FDS') != '1':
        raise ValueError('Falta el socket de systemd')
    primary, policy, _ = read_config()
    host, port = endpoint.split(':')
    if str(primary.ip) != host:
        raise ValueError('La dirección del panel ha cambiado')
    opened, groups = listeners(primary, policy, dev, (host, int(port)))
    for num, sock in enumerate(opened, 3):
        if sock.fileno() != num:
            os.dup2(sock.fileno(), num)
        os.set_inheritable(num, True)
    os.environ['LISTEN_FDS'] = str(len(opened))
    helper = str(D/'current/ucg-helper')
    os.execv(helper, [helper, 'panel', endpoint, groups, cert, key])


if __name__ == '__main__':
    try:
        action, *args = sys.argv[1:]
        if action == 'serve':
            serve(*args)
        elif action == 'check':
            if validate_live(*read_config()[:2]) != args[0]:
                raise ValueError('La interfaz de gestión ha cambiado')
        elif action == 'set':
            change(*args)
        else:
            raise ValueError('Operación no admitida')
    except (OSError, ValueError, sp.SubprocessError) as exc:
        sys.exit('Panel HTTPS · ' + str(exc))
