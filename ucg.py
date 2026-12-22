#!/usr/bin/env python3
"""Administrador local de gateways UniFi. Python >= 3.9, OpenSSH y htpasswd."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from contextvars import ContextVar
import getpass
import hashlib
import io
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import shutil
import subprocess as sp
import sys
import tarfile
import tempfile
from compat import (AGH, TS, REGISTRY, PRIVATE, PLATFORMS, Facts, advertised, artifacts, check_binary,
                    choose_ports, lan, port, source, validate_lans)
import panel_access
from profile_import import load_profile, merge, enabled_ids

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache"
GATEWAY = ROOT / "gateway"
VERSION = "1.4.11"
generated_password = None
HELPER_SHA = PLATFORMS["arm64"].helper_digest
FILTERS = [
    (1, "AdGuard DNS filter"),
    (24, "1Hosts (Lite)"),
    (5, "OISD Blocklist Small"),
    (33, "Steven Black's List"),
]
SOURCES = artifacts("arm64")
REMOTE = "/data/ucg-fiber/current/manage"


def sources_for(arch):
    return SOURCES if arch == "arm64" else artifacts(arch)


def verified(file, pin):
    h = hashlib.sha256()
    with file.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    if h.hexdigest() != pin:
        raise ValueError(f"No coincide el SHA-256 de {file.name}. No se ejecutará.")


_shown = ContextVar('shown', default=None)


@contextmanager
def interactive(*, brief=False):
    """Only fold repeated informational lines inside one interactive session."""
    token = _shown.set({"brief": brief})
    try:
        yield
    finally:
        _shown.reset(token)


def report(key, *parts, force=False):
    """Always show new or changed details and all error messages."""
    last = _shown.get()
    if not force and last and last.get('brief'):
        if (key in ('local-panel','listeners','clients','filters','panel','memory','ts-default','planned')
                or isinstance(key,tuple) and key[0]=='lan'):
            return
    if force or last is None or last.get(key) != parts:
        print(*parts, flush=True)
    if last is not None:
        last[key] = parts


def selected_sources(arch, apps):
    selected_apps = REGISTRY.members(apps)
    owners = {'AdGuardHome':'adguard', 'tailscale':'tailscale', 'tailscaled':'tailscale'}
    selected = {}
    for key, artifact in sources_for(arch).items():
        app = {owners.get(binary) for binary in artifact[2]}
        if None in app or len(app) != 1:
            raise ValueError('Paquete de aplicación sin identificar')
        if app.pop() in selected_apps:
            selected[key] = artifact
    return selected


def fetch(arch="arm64", apps="both"):
    CACHE.mkdir(mode=0o700, exist_ok=True)
    for name, (url, pin, _) in selected_sources(arch, apps).items():
        path = CACHE / name
        if not path.exists():
            with tempfile.TemporaryDirectory(dir=CACHE) as d:
                temp = Path(d) / name
                sp.run(["curl", "-q", "--proto", "=https", "--proto-redir", "=https",
                        "-fsSL", "--max-time", "180", "--retry", "2", "-o", str(temp), url],
                       check=True)
                verified(temp, pin)
                temp.replace(path)
        verified(path, pin)
        report(('checksum',name),f"SHA-256 OK · {name}")


def linux_bcrypt(password):
    """Use libxcrypt on UniFi OS. No password is passed in the argument list."""
    import ctypes as ct
    try:
        lib=ct.CDLL('libcrypt.so.1')
        salt=ct.create_string_buffer(128)
        lib.crypt_gensalt_rn.argtypes=[ct.c_char_p,ct.c_ulong,ct.c_char_p,ct.c_int,ct.c_char_p,ct.c_int]
        lib.crypt_gensalt_rn.restype=ct.c_char_p
        lib.crypt.argtypes=[ct.c_char_p,ct.c_char_p]
        lib.crypt.restype=ct.c_char_p
        if not lib.crypt_gensalt_rn(b'$2b$',11,os.urandom(16),16,salt,len(salt)):
            raise ValueError('El router no admite bcrypt con libxcrypt')
        digest=lib.crypt(password.encode(),salt.value)
        if not digest or not re.fullmatch(rb'\$2[aby]\$11\$[./a-zA-Z0-9]{53}',digest):
            raise ValueError('Fallo al preparar la contraseña de AdGuard')
        return digest.decode('ascii')
    except (OSError,AttributeError) as err:
        raise ValueError('Se necesita libxcrypt con bcrypt o htpasswd. Puedes instalar desde el ordenador.') from err

def credentials(trial, temporary=None):
    tool = shutil.which("htpasswd") or "/usr/sbin/htpasswd"
    if trial:
        pw = temporary or secrets.token_urlsafe(32)
    elif generated_password is not None:
        pw=generated_password
    else:
        if not sys.stdin.isatty():
            raise ValueError("Para elegir la contraseña de AdGuard abre una terminal interactiva")
        pw = getpass.getpass("Nueva contraseña de AdGuard Home para admin (12–72 bytes): ")
        if not 12 <= len(pw.encode()) <= 72 or any(c in pw for c in '\r\n\0'):
            raise ValueError("Contraseña no válida")
        if pw != getpass.getpass("Repítela: "):
            raise ValueError("Las contraseñas no coinciden")
    if not os.path.isfile(tool):
        if sys.platform.startswith("linux"):return linux_bcrypt(pw)
        raise ValueError("Falta htpasswd en este ordenador (apache2-utils en Debian)")
    raw = sp.run([tool, "-niB", "-C", "11", "admin"], input=(pw + "\n").encode(),
                 stdout=sp.PIPE, check=True).stdout.decode().strip()
    if not re.fullmatch(r"admin:\$2[aby]\$11\$[./a-zA-Z0-9]{53}", raw):
        raise ValueError("htpasswd no ha producido un hash bcrypt válido")
    return raw.split(":", 1)[1]


def config(password_hash, address=None, trial=False, zones=(), full=False, exercise=False,
           ports=(1053, 13000, 13443), extra=(), origins=(), upstreams=(), gateway_ips=()):
    hosts = ["127.0.0.1"]
    clients = ["127.0.0.0/8" if exercise else "127.0.0.1/32"]
    addresses = ([address] if address else []) + list(extra)
    validate_lans(addresses)
    hosts.extend(str(a.ip) for a in addresses)
    if origins:
        for origin in origins:
            n = ipaddress.IPv4Network(origin, strict=True)
            selected = [a for a in addresses if n.subnet_of(a.network)]
            if len(selected) != 1 or n.prefixlen < 16:
                raise ValueError("El cliente DNS debe pertenecer a una LAN de escucha y usar /16 o más específico")
            clients.append(source(origin, selected[0]))
    else:
        if any(a.network.prefixlen < 16 for a in addresses):
            raise ValueError("Indica --dns-from para acotar el acceso DNS en LAN más amplias que /16")
        clients.extend(str(a.network) for a in addresses)
    ups = list(upstreams) or ["https://1.1.1.1/dns-query", "https://1.0.0.1/dns-query"]
    own = set(hosts).union(map(str, gateway_ips))
    for entry in ups:
        match = re.fullmatch(r"https://([0-9.]+)/dns-query", entry)
        target = ipaddress.IPv4Address(match[1] if match else entry)
        if str(target) in own or target.is_loopback or target.is_link_local or target.is_multicast or not (
                target.is_global or any(target in n for n in PRIVATE)):
            raise ValueError("Elige otro DNS de salida, independiente del gateway")
    if exercise:
        ups = ["https://127.0.0.1:5533/dns-query"]
    for entry in zones:
        domain, _, resolver = entry.partition("=")
        labels = domain.split(".")
        if len(domain) > 253 or not all(re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", l)
                                         for l in labels):
            raise ValueError("Usa --zone dominio.local=IP")
        target = ipaddress.IPv4Address(resolver)
        if not any(target in n for n in PRIVATE) or str(target) in own:
            raise ValueError("El DNS interno debe ser una IP privada diferente del UCG")
        ups.append(f"[/{domain}/]{target}")
    filters = [] if trial and not exercise else [{
        "enabled": True, "id": fid, "name": name,
        "url": f"https://adguardteam.github.io/HostlistsRegistry/assets/filter_{fid}.txt",
    } for fid, name in (FILTERS if full or exercise else FILTERS[:1])]
    # YAML flow syntax for lists. Avoid a YAML dependency on the gateway.
    probe = "  - '||ucg-allow.test^$dnsrewrite=NOERROR;A;192.0.2.123'\n" if trial else ""
    return f"""http:
  address: 127.0.0.1:{ports[1]}
users:
  - name: admin
    password: {json.dumps(password_hash)}
auth_attempts: 5
block_auth_min: 15
language: es
log:
  enabled: true
  verbose: false
dns:
  bind_hosts: {json.dumps(hosts)}
  port: {ports[0]}
  allowed_clients: {json.dumps(clients)}
  upstream_dns: {json.dumps(ups)}
  serve_plain_dns: true
  use_private_ptr_resolvers: false
  cache_size: 4194304
  ratelimit: 50
  ratelimit_subnet_len_ipv4: 32
querylog:
  enabled: true
  file_enabled: false
  size_memory: 500
statistics:
  enabled: true
  interval: 24h
filtering:
  protection_enabled: true
  filtering_enabled: true
  blocking_mode: default
  filters_update_interval: {0 if exercise else 24}
filters: {json.dumps(filters)}
user_rules:
  - '||ucg-block.test^'
{probe}dhcp:
  enabled: false
schema_version: 35
""".encode()


def seed_list(fid):
    """Only download built-in public lists. Never follow URLs from an imported profile here."""
    if fid not in {i for i,_ in FILTERS}:
        raise ValueError("Identificador de lista no previsto")
    url=f"https://adguardteam.github.io/HostlistsRegistry/assets/filter_{fid}.txt"
    with tempfile.TemporaryDirectory() as d:
        f=Path(d)/'filter.txt'
        sp.run(["curl","-q","--proto","=https","--proto-redir","=https","-fsSL",
                "--max-time","60","--retry","1","--max-filesize","33554432",
                "-o",str(f),url],check=True)
        if not 1024<=f.stat().st_size<=32*1024*1024:
            raise ValueError("El tamaño de la lista recibida no es válido")
        data=f.read_bytes()
        if b'\x00' in data or b'<html' in data[:512].lower() or data.count(b'\n')<100:
            raise ValueError("El contenido de la lista recibida no es válido")
        return data


class CheckedBinary:
    """Validate the ELF header and hash the same bounded chunks tarfile copies."""
    def __init__(self, stream, arch, name):
        self.stream, self.arch, self.name = stream, arch, name
        self.digest = hashlib.sha256()
        self.seen = 0

    def read(self, size):
        data = self.stream.read(size)
        if not self.seen:
            check_binary(data, self.arch, self.name)
        self.seen += len(data)
        self.digest.update(data)
        return data


def manager_source():
    """Only compiled-in app IDs enter the manager, never answers or commands."""
    source = (GATEWAY / "manage").read_bytes()
    marker = b"LOCAL_KEYS=()"
    if marker not in source:
        # The installed, hash-checked copy already contains the allowlist.
        return source
    return source.replace(marker, b"LOCAL_KEYS=(" + ' '.join(REGISTRY.local).encode('ascii') + b")", 1)


def app_profile(value):
    REGISTRY.members(value)
    return value


def local_payload(apps, answers):
    for key, values in REGISTRY.settings(apps, answers).items():
        service = REGISTRY.local[key]
        body = service.source(ROOT)
        template = (GATEWAY / 'local.service').read_bytes()
        unit = template.replace(b'@APP@',key.encode('ascii'))
        yield key, service.card.version, body, unit, json.dumps(values,sort_keys=True).encode()+b'\n'


def package(destination, initial=None, address=None, panel=None, lists=None, *,
            arch="arm64", ports=(1053, 13000, 13443), extra=(), origins=(), expected=(), apps="both", seed=False, settings=None, update=False):
    """Build only from checked regular members, never unpack upstream paths."""
    selected = REGISTRY.members(apps)
    payload = list(local_payload(apps, {} if settings is None else settings))
    if 'adguard' not in selected and any([initial,address,panel,lists,extra,origins,expected]):
        raise ValueError("El paquete no incluye AdGuard")
    fetch(arch, apps)
    hashes = []
    with tarfile.open(destination, "w:gz", compresslevel=2) as out:
        def add(name, body, mode=0o600, track=True):
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(body), mode
            out.addfile(info, io.BytesIO(body))
            if track:
                hashes.append(hashlib.sha256(body).hexdigest() + "  " + name + "\n")

        for file, (_, pin, members) in selected_sources(arch, apps).items():
            verified(CACHE/file,pin)
            expected_paths = {path.removeprefix("./"): name for name, path in members.items()}
            found = set()
            with tarfile.open(CACHE/file, mode="r|gz", bufsize=65536) as src:
                for member in src:
                    name = expected_paths.get(member.name.removeprefix("./"))
                    if name is None:
                        continue
                    if name in found or not member.isreg() or not 52 <= member.size <= 128 << 20:
                        raise ValueError(f"Contenido no reconocido: {name}")
                    info = tarfile.TarInfo(name)
                    info.size, info.mode = member.size, 0o700
                    with src.extractfile(member) as stream:
                        binary = CheckedBinary(stream, arch, name)
                        out.addfile(info, binary)
                    if binary.seen != info.size:
                        raise ValueError(f"Ejecutable incompleto: {name}")
                    hashes.append(binary.digest.hexdigest() + "  " + name + "\n")
                    found.add(name)
                if found != set(members):
                    raise ValueError(f"Faltan ejecutables en {file}")
        files = ["manage", "on-boot", "updates.py", "updates.service"]
        versions = [f"UniFi Gateway {VERSION}", arch]
        if 'adguard' in selected:
            files += ["adguard.service","dns.service","panel.service","panel.socket","lan.py"]
            versions.append(f"AdGuard Home {AGH}")
            helper = (ROOT / "helper" / f"ucg-{arch}").read_bytes()
            if hashlib.sha256(helper).hexdigest() != PLATFORMS[arch].helper_digest:
                raise ValueError("Huella del auxiliar HTTPS incorrecta")
            check_binary(helper, arch, "ucg-helper")
            add("ucg-helper", helper, 0o700)
        if 'tailscale' in selected:
            files += ["tailscale.service","ts_options.py"]
            versions.append(f"Tailscale {TS}")
        if REGISTRY.has(apps, 'adguard', 'tailscale'):
            files += ["tsdns.py", "tsdns.service"]
        for key, version, body, unit, config_json in payload:
            versions.append(f"Local {key} {version}")
            add(f"local/{key}.py", body)
            add(f"local/{key}.service", unit)
            if not update:
                add(f"init-{key}.json", config_json, track=False)
        for file in files:
            add(file, manager_source() if file=="manage" else (GATEWAY / file).read_bytes(), 0o700 if "." not in file else 0o600)
        add('abrir',(GATEWAY/'abrir').read_bytes(),0o700)
        for file in ('router.py','instalar.py','selector.py','panel_access.py','compat.py','profile_import.py','ucg.py',
                     'gateway/manage','gateway/__init__.py','gateway/lan.py'):
            add('ui/'+file,(ROOT/file).read_bytes())
        add("architecture", (arch + "\n").encode())
        add("components", (apps + "\n").encode())
        add("versions", (" · ".join(versions)+"\n").encode())
        add("SHA256SUMS", "".join(hashes).encode(), track=False)
        if initial:
            add("init.yaml", initial, track=False)
            add("ports.conf", (" ".join(map(str, ports)) + "\n").encode(), track=False)
            if expected:
                if seed:
                    for fid in expected:
                        body=seed_list(fid)
                        add(f"initial-filters/{fid}.txt",body,track=False)
                        print(f"Lista {fid} recibida por HTTPS · {len(body)//1024} KiB")
                add("expected-lists", "".join(f"{fid}\n" for fid in expected).encode(), track=False)
            if extra:
                add("extra-lans", "".join(str(a) + "\n" for a in extra).encode(), track=False)
            if origins:
                add("allowed-dns", "".join(str(ipaddress.IPv4Network(a)) + "\n" for a in origins).encode(), track=False)
        if address:
            add("address", (str(address)+"\n").encode(), track=False)
        if panel:
            add("panel.conf", (" ".join(panel)+"\n").encode(), track=False)
        if lists:
            add("exercise", (GATEWAY / "exercise").read_bytes(), 0o700, track=False)
            for fid, _ in FILTERS:
                body = (lists / f"{fid}.txt").read_bytes()
                if not 1000 <= len(body) <= 16*1024*1024:
                    raise ValueError(f"Tamaño inesperado en la lista {fid}")
                add(f"list-{fid}.txt", body, track=False)


def transport(ssh,cmd):
    # Only an explicitly empty list selects the local router. Missing SSH
    # arguments must never make a desktop invocation run a root command locally.
    if ssh==[]:return cmd
    if not ssh:raise ValueError('Conexión no definida')
    return [*ssh,shlex.join(cmd)]

def ts_info(output):
    obj=json.loads(output)
    if (not isinstance(obj,dict) or set(obj)!={'state','hostname','incoming','exit_node','subnets','protected'}
        or not isinstance(obj['hostname'],str) or not re.fullmatch('[a-z0-9-]{0,63}',obj['hostname'])
        or not isinstance(obj['state'],str)
        or obj['state'] not in ('Stopped','Starting','Running','NeedsMachineAuth','NeedsLogin','NoState')
        or not isinstance(obj['subnets'],list) or not all(isinstance(s,str) for s in obj['subnets'])
        or not all(type(obj[k]) is bool for k in ('incoming','exit_node','protected'))):
        raise ValueError('Respuesta del nodo no reconocida')
    advertised(obj['subnets'])
    return obj


def execute(ssh, action, args=(), data=None, *, status_view=None):
    cmd = ["bash", "-s", "--", "doctor", *args] if action == "doctor" else [REMOTE, action, *args]
    if action=='ts-info':
        return ts_info(sp.check_output(transport(ssh,cmd),timeout=30))
    if action=='status' and status_view is not None:
        # Only the read-only status command is buffered. Login and error streams stay live.
        proc=sp.run(transport(ssh,cmd),input=data,stdout=sp.PIPE)
        output=proc.stdout.decode(errors='replace')
        if proc.returncode:
            print(output,end='',flush=True)
            proc.check_returncode()
        return status_view(output)
    if action in ("repair", "uninstall", "purge"):
        # A fresh installer must be able to repair an interrupted older
        # release with the recovery logic that came in the verified ZIP.
        cmd = ["bash", "-s", "--", action]
        data = manager_source()
    if action == "doctor":
        proc = sp.run(transport(ssh,cmd), input=data, stdout=sp.PIPE)
        output = proc.stdout.decode(errors="replace")
        for line in output.splitlines():
            failed = bool(proc.returncode)
            if line.startswith("UCG_LAN="):
                report(('lan',line[8:]),"LAN disponible ·",line[8:],force=failed)
            elif line.startswith("UCG_"):
                continue
            elif (line in ("· Instalación existente. Usa status, update o repair.",
                           "· Recuperación adicional disponible con UniFi Common",
                           "· Tras actualizar el firmware comprueba status antes de recuperar los servicios")
                  or re.fullmatch(r"· .+ · Linux \w+ · UniFi OS [0-9.]+ · Network [0-9.]+",line)):
                report(('platform',line),line,force=failed)
            elif re.fullmatch(r"· Disponibles \d+ MiB en /data y \d+ MiB RAM",line):
                # The preflight still checks memory on each run and reports low resources separately.
                if failed or _shown.get() is None or 'memory' not in _shown.get():
                    report('memory',line,force=failed)
            else:
                print(line)
        if proc.returncode:
            raise ValueError("Diagnóstico interrumpido. No se ha cargado ningún archivo")
        facts = Facts.parse(output)
        if facts.link:
            report('site',"Site Manager · conexión TCP 8883", "detectada" if facts.link[0]=='yes' else "sin confirmar",
                  "· HTTPS", "correcto" if facts.link[1]=='yes' else "sin confirmar")
        if facts.custom:
            print("Este equipo utiliza reglas personalizadas. La actualización automática está bloqueada.")
        return facts
    sp.run(transport(ssh,cmd), input=data, check=True)


def upload(ssh, action, archive):
    if action not in ("trial", "install", "update", "exercise"):
        raise ValueError("Operación de carga desconocida")
    digest=hashlib.sha256()
    with archive.open('rb') as src:
        for chunk in iter(lambda:src.read(1024*1024),b''):digest.update(chunk)
    verified_sum=digest.hexdigest()
    run = f"""set -eu
umask 077
cd /data
dir=$(mktemp -d /data/.ucgf-test.XXXXXXXX)
trap 'cd /data; rm -r -- "$dir"' EXIT
trap 'exit 1' INT HUP TERM
cd "$dir"
cat > payload.tgz
echo "{verified_sum}  payload.tgz" | sha256sum --check --status
tar -xzf payload.tgz
rm payload.tgz
sha256sum --quiet -c SHA256SUMS
./manage {action}
"""
    with archive.open('rb') as f:
        sp.run(transport(ssh,["bash","-c",run]),stdin=f,check=True)


def main(argv=None, connection=None):
    p = argparse.ArgumentParser(description="Tailscale y AdGuard Home para gateways UniFi OS 6.0.19 y Network 11.1.61")
    p.add_argument("--host", default="192.168.1.1", help="IP LAN privada del UCG (por defecto 192.168.1.1)")
    p.add_argument("--ssh-port", type=int, default=22, help="puerto SSH de la consola")
    p.add_argument("--identity", type=Path, help="clave privada local para SSH")
    p.add_argument("--apps", type=app_profile, default="both", help="both o selección por ID del catálogo")
    actions = p.add_subparsers(dest="action", required=True, title="Operaciones")
    for action, description in (

        ("doctor", "comprobar requisitos, solo lectura"),
        ("trial", "prueba aislada y temporal, sin login, antes de instalar"),
        ("status", "estado y comprobación de DNS"),

        ("dns-off", "retirar la redirección opcional"),
        ("repair", "reponer servicios desde /data, sin descargar"),
        ("update", "actualizar al paquete verificado de esta carpeta"),
        ("rollback", "volver a la versión anterior y su configuración DNS"),
        ("uninstall", "desactivar y conservar datos"),
        ("ts-info", "ver solo las opciones del nodo Tailscale"),
        ("ts-pause", "pausar Tailscale sin borrar su identidad"),
        ("ts-resume", "reanudar Tailscale con las opciones guardadas"),
        ("tsdns-on", "filtrar el DNS de la IP de gestión recibido por Tailscale"),
        ("tsdns-off", "retirar solo el filtrado de DNS por Tailscale"),
        ("tsdns-status", "comprobar la integración de DNS por Tailscale"),
        ("updates-check", "buscar versiones estables sin instalarlas"),
        ("updates-apply", "buscar e instalar actualizaciones verificadas de las aplicaciones"),
        ("updates-on", "activar las actualizaciones de las aplicaciones cada 24 horas"),
        ("updates-off", "desactivar las actualizaciones automáticas"),
    ):
        sub=actions.add_parser(action, help=description)
        if action=='trial':
            sub.add_argument('--app-settings', type=json.loads, default={})
            sub.add_argument('--repeat',action='store_true',help='ensayo aislado aun con una instalación activa')
    fetcher = actions.add_parser("fetch", help="descargar y verificar binarios sin acceder al gateway")
    fetcher.add_argument("--arch", choices=PLATFORMS.keys(), default="arm64")
    tunnel = actions.add_parser("panel", help="abrir un túnel al panel local de AdGuard Home")
    tunnel.add_argument("--web-port", type=port, help="puerto HTTP del gateway")
    tunnel.add_argument("--local-port", type=port, default=13000)
    for act, help_text in (("install", "instalar los servicios elegidos"),
                           ("plan", "comprobar la configuración antes de instalar, sin cambios")):
        inst = actions.add_parser(act, help=help_text)
        inst.add_argument("--app-settings", type=json.loads, default={})
        inst.add_argument("--lan", type=lambda v: v if v == "auto" else lan(v), help="IP/prefijo LAN o auto")
        inst.add_argument("--extra-lan", type=lan, action="append", default=[], help="otra IP/prefijo LAN para DNS")
        inst.add_argument("--dns-from", action="append", default=[], help="limitar el DNS a esta IP o subred, repetible")
        inst.add_argument("--zone", action="append", default=[], help="dominio.local=IP para reenvío privado")
        inst.add_argument("--upstream", action="append", default=[], help="DNS de salida IPv4 o https://IP/dns-query")
        filtering = inst.add_mutually_exclusive_group()
        filtering.add_argument("--four-lists", action="store_true", help="AdGuard, 1Hosts Lite, OISD Small y Steven Black")
        filtering.add_argument("--import-adguard", type=Path, help="copiar solo listas, reescrituras y filtros personalizados (esquema 35)")
        inst.add_argument("--panel-from", help="IPs o redes autorizadas para HTTPS, separadas por comas")
        inst.add_argument("--local-dns", action="store_true", help="mantener el DNS en localhost con panel LAN")
        inst.add_argument("--dns-port", type=port, help="puerto UDP/TCP de AdGuard (automático desde 1053)")
        inst.add_argument("--panel-port", type=port, help="puerto HTTPS (automático desde 13443)")
        inst.add_argument("--web-port", type=port, help="puerto HTTP interno (automático desde 13000)")
    login = actions.add_parser("login", help="vincular este nodo a Tailscale, sin anunciar rutas")
    login.add_argument("--hostname", default="ucg-fiber", help="nombre del equipo en Tailscale")
    bench = actions.add_parser("exercise", help="instalación efímera y carga con cuatro listas locales")
    bench.add_argument("--lists", type=Path, required=True, help="directorio con 1.txt, 24.txt, 5.txt y 33.txt")
    bench.add_argument("--lan", type=lan, required=True)
    bench.add_argument("--panel-from", required=True, help="IP concreta del Mac de prueba")
    dns = actions.add_parser("dns-on", help="redirigir solo clientes elegidos que consulten al propio gateway")
    dns.add_argument("--lan", type=lan, required=True)
    dns.add_argument("--from", type=str, dest="client", required=True, help="IP o subred de clientes")
    for action in ('lan-on','lan-preview'):
        scoped=actions.add_parser(action,help="varias redes DNS, una opción --scope IP/prefijo=origen por red")
        scoped.add_argument('--scope',action='append',required=True)
        scoped.add_argument('--shared-listener',action='store_true',
                            help='usar la IP de gestión como destino local para todas las redes elegidas')
    routes = actions.add_parser("routes", help="sustituir los anuncios de Tailscale de este nodo")
    routes.add_argument("--subnet", action="append", default=[])
    routes.add_argument("--exit-node", action="store_true")
    routes.add_argument("--allow-incoming", action="store_true",
                        help="aceptar conexiones de la red Tailscale según sus controles de acceso")
    ts_opts=actions.add_parser('ts-options',help='ajustar el nombre, las entradas, subredes y salida del nodo')
    ts_opts.add_argument('--hostname',default='')
    ts_opts.add_argument('--subnet',action='append',default=[])
    ts_opts.add_argument('--exit-node',action='store_true')
    ts_opts.add_argument('--allow-incoming',action='store_true')
    actions.add_parser("purge", help="eliminar también datos y claves").add_argument("--confirm", required=True, choices=["BORRAR"])
    opts = p.parse_args(argv)
    action = opts.action
    apps = opts.apps
    settings = REGISTRY.settings(apps,getattr(opts,"app_settings",{}))
    if not REGISTRY.has(apps,"adguard") and action in ("plan","install") and any(
            vars(opts).get(x) for x in ("lan","extra_lan","dns_from","zone","upstream","four_lists",
                                         "import_adguard","panel_from","local_dns","dns_port","panel_port","web_port")):
        raise ValueError("Retira las opciones de AdGuard si no lo has seleccionado")
    if action=="exercise" and apps!="both":
        raise ValueError("El ensayo de carga avanzado utiliza ambos servicios")
    if action == "fetch":
        return fetch(opts.arch, apps)
    host = ipaddress.IPv4Address(opts.host)
    if not any(host in n for n in PRIVATE):
        raise ValueError("El destino debe ser una IP privada del UCG")
    if not 1 <= opts.ssh_port <= 65535:
        raise ValueError("El puerto SSH no es válido")
    ssh = ["ssh", "-p", str(opts.ssh_port), "-o", "ConnectTimeout=8", "-o", "ServerAliveInterval=20",
           "-o", "StrictHostKeyChecking=ask", "-o", "ForwardAgent=no", "-o", "ForwardX11=no"]
    if opts.identity:
        ssh += ["-o", "IdentitiesOnly=yes", "-i", str(opts.identity)]
    ssh += ["root@" + str(host)]
    if connection is not None:
        ssh = connection
    if action == "panel":
        saved = CACHE / f"ports-{host}"
        target = opts.web_port or (port(saved.read_text().split()[0]) if saved.exists() else 13000)
        print(f"Abre http://127.0.0.1:{opts.local_port} mientras dure esta sesión. Ctrl+C para cerrar.", flush=True)
        return sp.run([*ssh[:-1], "-N", "-o", "ExitOnForwardFailure=yes",
                       "-L", f"127.0.0.1:{opts.local_port}:127.0.0.1:{target}", ssh[-1]], check=True)
    if action in ("install", "plan", "trial", "update", "doctor", "exercise"):
        address = getattr(opts, "lan", None)
        extra = getattr(opts, "extra_lan", [])
        panel = None
        allow = getattr(opts, "panel_from", None)
        local = getattr(opts, "local_dns", False)
        if allow:
            if not address or (address != "auto" and address.ip != host):
                raise ValueError("El panel requiere --lan y la misma IP del router que --host")
            if not all("." in v for v in allow.split(",")):
                raise ValueError("Indica IP o CIDR para el panel")
            if address != "auto" and action=="exercise":
                normalized = source(allow, address)
                if not normalized.endswith("/32"):
                    raise ValueError("La prueba solo permite un Mac")
        if local and not allow:
            raise ValueError("Con --local-dns indica la IP del panel mediante --panel-from y --lan")
        if (extra or getattr(opts, "dns_from", [])) and (not address or local):
            raise ValueError("Para configurar más LAN o clientes hace falta activar el DNS de la LAN")
        requested = tuple(getattr(opts, key, None) for key in ("dns_port", "web_port", "panel_port"))
        choose_ports(requested, set(), bool(allow))
        facts = execute(ssh, "doctor", (apps,), data=manager_source())
        if action == "doctor":
            return facts
        if action == "update":
            if facts.custom:
                raise ValueError("Se conservan las reglas personalizadas de esta instalación")
            apps=facts.apps
            settings=REGISTRY.settings(apps,{})
        if facts.existing and (action in ("install", "exercise") or (action=="trial" and not opts.repeat)):
            raise ValueError("Ya existe una instalación. Consulta status o utiliza repair o update")
        if action == "update" and not facts.existing:
            raise ValueError("No hay una instalación que actualizar")
        if address:
            address = facts.resolve(address, host)
        extra = [facts.resolve(a, host) for a in extra]
        if allow:
            if action == "exercise":
                policy = source(allow, address)
                if not policy.endswith("/32"):
                    raise ValueError("La prueba solo permite un Mac")
            else:
                if not facts.gateway_python:
                    raise ValueError("El panel requiere Python 3.9 o posterior en el gateway")
                policy = panel_access.encode(facts, address, allow)
            panel = (str(address), policy)
        if local or action == "exercise":
            address = None
        ports = (1053, 13000, 13443)
        first = None
        expected=[]
        if settings and not facts.gateway_python:
            raise ValueError("Los servicios locales necesitan Python 3.9 o posterior")
        if action == "plan":
            for key, version, *_ in local_payload(apps,settings):
                report(("service",key),f"{REGISTRY.labels[key]} · {version} · sin acceso a la red")
        if not REGISTRY.has(apps, "adguard"):
            if REGISTRY.has(apps, "tailscale"):
                report("ts-default","Tailscale · sin aceptar DNS ni rutas, con cortafuegos de Tailscale desactivado y acceso entrante bloqueado.")
            if action=="plan":
                report("planned","Simulación completada sin cambios.")
                return facts
        elif action in ("install", "plan"):
            ports = choose_ports(requested, facts.busy, bool(panel))
            profile = load_profile(opts.import_adguard) if opts.import_adguard else None
            expected = enabled_ids(profile) if profile else [fid for fid, _ in (FILTERS if opts.four_lists else FILTERS[:1])]
            # Validate everything before requesting any credentials or writing the bundle.
            def build_config(pw):
                base = config(pw, address, zones=opts.zone, full=opts.four_lists, ports=ports,
                              extra=extra, origins=opts.dns_from, upstreams=opts.upstream,
                              gateway_ips=[host, *(lan(k).ip for k in facts.addresses)])
                return merge(base, profile) if profile else base
            build_config("preview")
            listeners = ["127.0.0.1"] + ([str(address.ip)] if address else []) + [str(x.ip) for x in extra]
            report('listeners',f"DNS UDP y TCP · {', '.join(listeners)} · puerto {ports[0]}")
            access = opts.dns_from or [str(a.network) for a in ([address] if address else []) + extra]
            report('clients',"Clientes DNS · " + (", ".join(access) if access else "solo el router"))
            report('filters',f"Listas activas · {len(expected)}" + (" · Tailscale sin vincular" if REGISTRY.has(apps,"tailscale") else ""))
            if profile:
                print("Solo se importarán listas, reescrituras y filtros personalizados.")
                print(f"Reescrituras · {len(profile['filtering']['rewrites'])} · Reglas personales · {len(profile['user_rules'])}")
                print("Los clientes, la red, los límites y los demás ajustes se definen en la instalación nueva.")
            report('local-panel',f"Panel interno · 127.0.0.1:{ports[1]}")
            if panel:
                report('panel',f"Panel HTTPS · https://{host}:{ports[2]} · origen {allow}")
            if action == "plan":
                if facts.existing:
                    print("Ya existe estado previo. No se puede instalar encima.")
                report("planned","Simulación completada sin cambios.")
                return facts
            first = build_config(credentials(False))
        elif action == "exercise":
            if ports[2] in facts.busy:
                raise ValueError("El ejercicio aislado necesita libre el puerto 13443")
            first = config(credentials(False), trial=True, exercise=True)
        elif action == "trial":
            first = config(credentials(True), trial=True)
        with tempfile.TemporaryDirectory() as d:
            filename = Path(d) / "bundle.tar.gz"
            package(filename, first, address, panel=panel, lists=getattr(opts, "lists", None),
                    arch=facts.arch, ports=ports, extra=extra, origins=getattr(opts, "dns_from", ()),
                    expected=expected if action == "install" else (), apps=apps,
                    settings=settings, update=action=="update",
                    seed=action=="install" and REGISTRY.has(apps,"adguard") and not opts.import_adguard)
            upload(ssh, action, filename)
        if action == "install" and REGISTRY.has(apps,"adguard"):
            try:
                meta = CACHE / f"ports-{host}"
                meta.write_text(f"{ports[1]} {ports[2] if panel else 0}\n")
            except OSError:
                print("Instalación completada. No se pudo guardar la preferencia del menú local.")
        return facts

    args = []
    if action == "login":
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", opts.hostname):
            raise ValueError("Nombre de Tailscale no válido. Usa letras minúsculas, números o guiones")
        args = [opts.hostname]
    if action == "dns-on":
        args = [str(opts.lan), source(opts.client, opts.lan)]
    if action in ('lan-on','lan-preview'):
        subnets=[]
        if opts.shared_listener:args.append('--shared-listener')
        for entry in opts.scope:
            left,sep,right=entry.partition('=')
            if not sep or not right:
                raise ValueError('Usa --scope IP/prefijo=origen')
            addr=lan(left)
            subnets.append(addr)
            args.append(f'{addr}={source(right,addr)}')
        validate_lans(subnets)
    if action in ("routes","ts-options"):
        if len(opts.subnet)>16:
            raise ValueError("Máximo de 16 redes")
        if (opts.subnet or opts.exit_node) and not opts.allow_incoming:
            raise ValueError("Revisa los permisos de la red Tailscale. Para anunciar rutas añade --allow-incoming")
        if action=="routes" and opts.allow_incoming and not (opts.subnet or opts.exit_node):
            raise ValueError("Para retirar los anuncios usa routes sin parámetros")
        args = [advertised(opts.subnet), str(opts.exit_node).lower()]
        if action=='ts-options':
            if opts.hostname and not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", opts.hostname):
                raise ValueError("Nombre de Tailscale no válido")
            args.extend([str(opts.allow_incoming).lower(),opts.hostname])
    result=execute(ssh, action, args)
    if action=='ts-info' and connection is None:
        print(json.dumps(result,ensure_ascii=False))
    return result


if __name__ == "__main__":
    try:
        main()
    except sp.CalledProcessError as e:
        print(f"Operación interrumpida en {e.cmd[0]} (código {e.returncode}). Comprueba el mensaje anterior.", file=sys.stderr)
        sys.exit(1)
    except (ValueError, OSError, tarfile.TarError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(130)
