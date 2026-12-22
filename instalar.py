#!/usr/bin/env python3
"""Asistente de UniFi Gateway. Se ejecuta en el ordenador del administrador."""
from __future__ import annotations
from contextlib import contextmanager
from dataclasses import dataclass, field
import hashlib
import panel_access
import http.client
import ipaddress as ip
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import ssl
import subprocess as sp
import sys
import tempfile
import textwrap
import ucg
from gateway.lan import probe, validate as validate_dns

from compat import OS_VERSION, NETWORK_VERSION, REGISTRY, Registry, LocalService, SAMPLE_SERVICE
import selector

# Dark and light 256-colour palettes, then the terminal's own basic colours.
# Keep the default foreground for ordinary text and never change the TTY theme.
_STYLES = {
    'title': ('1', '1', '1'),
    'accent': ('1;38;5;111', '1;38;5;26', '1;36'),
    'muted': ('38;5;248', '38;5;240', ''),
    'rule': ('38;5;240', '38;5;250', '2'),
    'green': ('38;5;79', '38;5;29', '32'),
    'gold': ('38;5;221', '38;5;130', '33'),
    'error': ('1;38;5;210', '1;38;5;124', '1;31'),
    'band': ('1;38;5;17;48;5;111', '1;38;5;231;48;5;26', '1;37;44'),
    'focus': ('1;38;5;231;48;5;237', '1;38;5;17;48;5;254', '1;37;44'),
    'picked': ('1;38;5;79;48;5;237', '1;38;5;22;48;5;254', '1;37;44'),
}


def ink(text, style='title', *, stream=None):
    term = os.environ.get('TERM','')
    if ('NO_COLOR' in os.environ or (term in ('','dumb','unknown') and os.environ.get('FORCE_COLOR')!='1')
            or not (stream or sys.stdout).isatty() or style == 'plain' or not text):
        return text
    bg = os.environ.get('COLORFGBG','').split(';')[-1]
    light = bg in ('7', '15', '231', '255')
    extended = '256color' in term or os.environ.get('COLORTERM','').lower() in ('truecolor','24bit')
    code = _STYLES[style][int(light) if extended else 2]
    return '\033['+code+'m'+text+'\033[0m' if code else text


def width():
    return max(28, min(84, shutil.get_terminal_size((80,24)).columns - 2))


def pair(left, right, shade='accent'):
    gap = width()-len(left)-len(right)
    if len(left)>width():
        note(left.lstrip(),len(left)-len(left.lstrip()),shade)
        if right:note(right)
    elif not right:
        print(ink(left,shade))
    elif gap >= 2:
        print(ink(left,shade)+' '*gap+ink(right,'muted'))
    else:
        print(ink(left,shade))
        if right:
            note(right)


def heading(title, tag=''):
    print()
    pair('  '+title,tag,'accent')


def app_heading(profile, key, *, advanced=False, registry=REGISTRY):
    """Use the installed profile order, never the number of cards in the catalog."""
    apps=registry.members(profile)
    position=apps.index(key)+1
    title=registry.labels[key]+(' · Avanzado' if advanced else '')
    heading(title, f'Aplicación {position} de {len(apps)}')


def note(text, pad=2, tone='plain'):
    for row in textwrap.wrap(text, max(18,width()-pad),break_on_hyphens=False,break_long_words=False):
        print(' '*pad+ink(row,tone))


def detail(label, value, tone='title'):
    """Keep long URLs and credentials intact, including on narrow consoles."""
    prefix = '  '+label+' · '
    if len(prefix)+len(value)>width():
        note(label,tone='muted')
        note(value,tone=tone)
    else:
        print(ink(prefix,'muted')+ink(value,tone))


def brand(where, installed=False, *, preview=False):
    print()
    version = 'UniFi App Store · '+ucg.VERSION
    right = 'MENÚ LOCAL' if installed else where
    platform = 'UniFi OS '+OS_VERSION+'   /   Network '+NETWORK_VERSION
    if width() >= 9 + max(len(platform),len(version)+len(right)+2):
        logo = ink('  █   █','accent')
        print(logo+'  '+ink(version)+' '*(width()-9-len(version)-len(right))+ink(right,'accent'))
        print(ink('  ▀▄▄▄▀','accent')+'  '+ink(platform,'muted'))
    else:
        pair('  '+version,right,'title')
        note('OS '+OS_VERSION+'  /  Network '+NETWORK_VERSION,tone='muted')
    print(ink('  '+'─'*(width()-2),'rule'))
    if preview:
        note('Vista previa local. Sin conexión al router ni cambios.',tone='muted')
    elif installed:
        note('Intro acepta el valor entre corchetes. Ctrl+C cancela.',tone='muted')
    else:
        note('Guarda una copia de UniFi. Usar la consola puede afectar a la garantía.',tone='gold')
        note('No grabes las contraseñas ni los enlaces privados.',tone='muted')


def option(i, label, active=False, digits=1):
    number = str(i).rjust(digits)
    code = ink(' '+number+' ','band' if active else 'accent')
    style = 'title' if active else 'plain'
    prefix = '  '+code+' '
    rows = textwrap.wrap(label, width()-digits-5, break_on_hyphens=False, break_long_words=False)
    for n,row in enumerate(rows):
        print((prefix if not n else ' '*(digits+5))+ink(row,style))


def stage(number, label):
    badge = f' {number} de 3 '
    print()
    lines = textwrap.wrap('· '+label, width()-len(badge)-2, break_on_hyphens=False)
    for i,line in enumerate(lines):
        lead = ink(badge,'band') if i==0 else ' '*len(badge)
        print('  '+lead+ink(line,'title'),flush=True)


def catalog(registry=REGISTRY):
    return selector.catalog(ink,registry.cards,registry=registry)


def preview_catalog(large=False):
    """Rehearse the same checkbox UI without looking for a gateway or credentials."""
    from compat import APPLICATIONS, App
    brand('VISTA PREVIA',preview=True)
    apps=APPLICATIONS
    if large and len(apps)<20:
        note('Las fichas «Demo» son ficticias. Prueba /vpn, n, p, * y / para ver todas.')
        apps+=tuple(App(f'demo{i}',f'Demo {i:02d}','Ejemplo','0.0',
                        'Ficha de prueba para recorrer el catálogo.')
                    for i in range(1,21-len(apps)))
    names=selector.catalog(ink,apps,preview=True)
    if names:
        heading('Has marcado '+str(len(names))+' de '+str(len(apps)))
        for name in names:
            note('✓ '+name,tone='green')
    note('Fin de la vista previa. No se han hecho cambios.')


def ask(prompt, default=''):
    line=prompt+(f' [{default}]' if default else '')+' > '
    if len(line)+2 > width() and sys.stdout.isatty():
        # Keep the confirmation verb and the typed answer together.
        subject,sep,verb=prompt.partition('. Para confirmar escribe ')
        if sep:
            note(subject+'.',tone='title')
            line='Para confirmar escribe '+verb+' > '
        if len(line)+2 > width():
            lines=textwrap.wrap(line.rstrip(),width()-2,break_long_words=False,break_on_hyphens=False)
            for row in lines[:-1]:
                note(row,tone='title')
            line=lines[-1]+' '
    answer=input(ink('  '+line,'accent')).strip()
    return answer or default

def ask_valid(prompt, default, parse):
    """Keep earlier answers when a field is invalid. Ctrl+C and EOF still cancel."""
    while True:
        raw=ask(prompt,default)
        try:
            return parse(raw)
        except ValueError as exc:
            note(str(exc).rstrip('.')+'. Vuelve a intentarlo o cancela con Ctrl+C.',tone='gold')

def node_name(default):
    def parse(name):
        if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',name):
            raise ValueError('Usa un nombre de 1 a 63 letras minúsculas, dígitos o guiones, sin guiones en los extremos.')
        return name
    return ask_valid('Nombre del equipo en Tailscale',default,parse)

def choice(prompt, labels, default=1, *, sections=None):
    heading(prompt)
    for i,label in enumerate(labels,1):
        if sections and i in sections:
            print()
            note('─ '+sections[i],tone='muted')
        option(i,label,i==default,len(str(len(labels))))
    while True:
        reply=ask('Elige',str(default))
        if reply in [str(i) for i in range(1,len(labels)+1)]:
            return int(reply)
        note('Escribe uno de los números de la lista.',tone='gold')

def endpoint(text):
    host,sep,port=text.partition(':')
    address=ip.IPv4Address(host)
    if not any(address in n and address not in (n.broadcast_address,n.network_address) for n in ucg.PRIVATE):
        raise ValueError('Utiliza la IPv4 privada de la consola')
    if not sep: port='22'
    if not re.fullmatch('[1-9][0-9]{0,4}',port) or int(port)>65535:
        raise ValueError('Indica la IP sola o con un puerto SSH válido')
    return str(address),port

def suggest():
    try:
        if sys.platform=='darwin':
            text=sp.check_output(['route','-n','get','default'],text=True,stderr=sp.DEVNULL,timeout=3)
            return endpoint(re.search(r'gateway:\s*([0-9.]+)',text)[1])[0]
        text=sp.check_output(['ip','-4','route','show','default'],text=True,stderr=sp.DEVNULL,timeout=3)
        hosts=re.findall(r'^default via ([0-9.]+)',text,re.M)
        return endpoint(hosts[0])[0] if len(hosts)==1 else ''
    except (OSError,ValueError,TypeError,sp.SubprocessError):
        return ''

@contextmanager
def session(host,port):
    # Reuse one verified connection. No private keys, SSH or VPN credentials are stored.
    with tempfile.TemporaryDirectory(prefix='ug-',dir='/tmp') as tmp:
        dst='root@'+host
        common=['ssh','-p',port,'-o','ConnectTimeout=9','-o','StrictHostKeyChecking=ask',
                '-o','ForwardAgent=no','-o','ForwardX11=no','-o','ClearAllForwardings=yes',
                '-o','ServerAliveInterval=20','-o','ServerAliveCountMax=3','-S',tmp+'/s']
        sp.run([*common,'-M','-N','-f','-o','ControlPersist=120',dst],check=True)
        try:
            yield [*common,'-o','ControlMaster=no',dst]
        finally:
            sp.run([*common,'-O','exit',dst],stdout=sp.DEVNULL,stderr=sp.DEVNULL,timeout=8)

def eligible_lans(facts):
    permitted=[]
    for addr,devs in facts.addresses.items():
        if len(devs)!=1 or not facts.zones.get(devs[0]):
            continue
        a=ucg.lan(addr)
        if sum(1 for items in facts.addresses.values() if devs[0] in items)>1:
            continue
        permitted.append(a)
    return permitted

def networks(facts,host):
    main=facts.resolve('auto',ip.IPv4Address(host))
    permitted=eligible_lans(facts)
    if main not in permitted:
        raise ValueError('La IP de gestión no se ha identificado como LAN local única de UniFi. Revisa las interfaces antes de instalar AdGuard.')
    return [main,*sorted([a for a in permitted if a!=main],key=lambda a:int(a.ip))]

def selection(text,available):
    numbers=text.split(',')
    if len(numbers)>16 or any(x.strip() not in {str(n+1) for n in range(len(available))} for x in numbers):
        raise ValueError('Elige hasta 16 redes por número, separadas por comas')
    selected=[available[int(x)-1] for x in numbers]
    if available[0] not in selected:
        raise ValueError('El asistente utiliza la red 1 para comprobar el panel y el DNS. Inclúyela en la selección.')
    ucg.validate_lans(selected)
    return [available[0]]+[x for x in selected if x!=available[0]]

def describe(facts,available):
    for n,a in enumerate(available,1):
        dev=facts.addresses[str(a)][0]
        zone=facts.zones[dev].split('_')[1]
        option(n,f'{a.network} · router {a.ip} · {dev} · {zone}',digits=len(str(len(available))))

def panel_prompt(facts, primary, current='', peer=''):
    available = panel_access.available(facts)
    if primary not in available:
        raise ValueError('Revisa la LAN de gestión. Debe estar activa y fuera de invitados.')
    available = [primary] + sorted((a for a in available if a != primary), key=lambda a:int(a.ip))
    heading('Acceso al panel web', 'AdGuard Home')
    note('El acceso a la web es independiente del DNS.',tone='muted')
    if current:
        detail('Ahora',panel_access.describe(current),'green')
    print()
    clients = {}
    for a in available:
        dev = facts.addresses[str(a)][0]
        for record in facts.neighbours:
            name, _, raw = record.partition(' ')
            if dev != name:
                continue
            try:
                addr = ip.IPv4Address(raw)
                ucg.source(raw, a)
            except ValueError:
                continue
            clients[addr] = dev
    codes = {f'E{i}':str(addr) for i,addr in enumerate(sorted(clients),1)}
    for i,a in enumerate(available,1):
        dev = facts.addresses[str(a)][0]
        option(i, f'{a.network} · {dev} · router {a.ip}', digits=len(str(len(available))))
    print()
    note('Escribe números de red o direcciones IP separados por comas.')
    if codes:
        note('?  Ver equipos detectados y sus códigos E1, E2…', tone='accent')
    note('El permiso sigue a la IP del equipo. Resérvala en UniFi.',tone='muted')
    default = 'conservar' if current else peer
    while True:
        raw = ask('Acceso al panel', default)
        if current and raw == 'conservar':
            return None
        if raw == '?' and codes:
            for code,addr in codes.items():
                print('  '+ink(f'{code:>4}','accent')+f'   {addr:<15}  '+ink(clients[ip.IPv4Address(addr)],'muted'))
            continue
        try:
            values = ','.join(codes.get(item.strip().upper(),item.strip()) for item in raw.split(','))
            selected = panel_access.selection(values, available)
            if not current and not any(ip.IPv4Address(peer) in n for n in selected):
                raise ValueError(f'Incluye tu equipo ({peer}) o su red para verificar la primera instalación')
            sources = ','.join(str(n) for n in selected)
            policy = panel_access.encode(facts,primary,sources)
        except ValueError as exc:
            note(str(exc) + '. Vuelve a intentarlo o cancela con Ctrl+C.',tone='gold')
            continue
        note('Acceso elegido · ' + panel_access.describe(policy),tone='green')
        if any(n.prefixlen < 32 for n in selected):
            note('Los equipos actuales y futuros de esas redes podrán abrir el inicio de sesión.',tone='gold')
        return sources


def change_panel(ssh,facts):
    raw = sp.check_output(ucg.transport(ssh,['cat','/data/ucg-fiber/panel.conf']),timeout=10)
    address,old = raw.decode('ascii').split()
    primary = ucg.lan(address)
    sources = panel_prompt(facts,primary,current=old)
    if sources is None:
        return
    policy = panel_access.encode(facts,primary,sources)
    if set(policy.split(',')) == set(old.split(',')):
        note('El panel ya permite esos orígenes.')
        return
    note('La selección sustituye a la anterior. Las IP omitidas perderán el acceso web.',tone='gold')
    note('Solo se reiniciará el panel HTTPS. Se mantienen DNS, usuarios y Tailscale.')
    if ask('Para guardar escribe APLICAR') != 'APLICAR':
        note('Cancelado sin cambios.')
        return
    ucg.execute(ssh,'panel-set',(hashlib.sha256(raw).hexdigest(),policy))
    note('Acceso del panel actualizado.',tone='green')


def adguard_settings(facts,host,*,profile=None,registry=REGISTRY):
    available=networks(facts,host)
    a=available[0]
    peer=facts.peer
    if not peer:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            sock.connect((host,53))
            peer=sock.getsockname()[0]
    try:
        src=ucg.source(peer,a)
    except ValueError as err:
        raise ValueError('Ejecuta el asistente desde un ordenador conectado directamente a la red de gestión, sin proxy ni VPN.') from err
    if profile is not None:
        note('Intro para probar en tu equipo. El panel quedará privado para '+peer+'.',tone='muted')
        note('Para ampliar la prueba a toda la red tendrás que reinstalar.',tone='gold')
        while True:
            answer=choice('¿Dónde quieres filtrar el DNS?',[
                'Solo en este equipo · '+peer,
                'Toda esta red · '+str(a.network),
                'Opciones avanzadas · redes y acceso al panel'])
            if answer!=2 or a.network.prefixlen>=16:break
            note('Red demasiado amplia. Elige un equipo o revisa las opciones avanzadas.',tone='gold')
        if answer!=3:
            # Use exactly the same validation as the advanced panel selector.
            panel_access.encode(facts,a,src)
            return dns_settings(a,peer,src,answer,[a],peer)
        app_heading(profile,'adguard',advanced=True,registry=registry)
    heading('Redes disponibles','AdGuard Home')
    note('Estas redes se usarán solo para elegir el ámbito del DNS.')
    print()
    describe(facts,available)
    while True:
        answer=choice('¿Quién usará AdGuard al consultar la IP del router?',
                      ['Solo este ordenador para probar','Toda la red 1','Elegir varias redes','Solo servicio local y panel, sin activar el puerto 53'])
        if answer not in (2,3) or a.network.prefixlen>=16:break
        note('La red de gestión es mayor que /16. Elige solo este ordenador o el servicio local.',tone='gold')
    def selected(raw):
        nets=selection(raw,available)
        for net in nets:ucg.source(str(net.network),net)
        return nets
    chosen=ask_valid('Números de red, incluyendo 1','1',selected) if answer==3 else [a]
    panel=panel_prompt(facts,a,peer=peer)
    return dns_settings(a,peer,src,answer,chosen,panel)


def dns_settings(a,peer,src,answer,chosen,panel):
    opts=['--lan',str(a),'--panel-from',peer if panel==src else panel]
    if answer==4:
        return opts+['--local-dns'],[]
    if answer==1: opts+=['--dns-from',peer]
    scopes=[]
    for net in chosen:
        if net!=a: opts+=['--extra-lan',str(net)]
        origin=src if answer==1 else ucg.source(str(net.network),net)
        scopes.append(f'{net}={origin}')
    return opts,scopes

def verify_https(ssh,host):
    cert=sp.check_output([*ssh,'cat /data/ucg-fiber/tls/cert.pem'],timeout=12,text=True)
    port=ucg.port(sp.check_output([*ssh,'cat /data/ucg-fiber/ports.conf'],timeout=12,text=True).split()[2])
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cadata=cert)
    c=http.client.HTTPSConnection(host,port,timeout=6,context=context)
    try:
        c.request('GET','/control/status')
        if c.getresponse().status!=401:
            raise ValueError('El panel no devolvió el control de acceso esperado')
    finally:
        c.close()
    detail('Panel comprobado',f'https://{host}:{port}/ · usuario admin','green')
    note('El certificado es local. Antes de entrar comprueba la huella SHA-256 mostrada por el router.')

def ensure_link(before,after):
    if not before.link or not after.link:
        raise RuntimeError('No se pudo comparar la conectividad del gateway.')
    if before.link[2:]!=after.link[2:] or any(a=='yes' and b!='yes' for a,b in zip(before.link[:2],after.link[:2])):
        raise RuntimeError('Ha cambiado la conectividad, una ruta o el DNS del gateway. Comprueba Site Manager antes de continuar.')
    if 'unknown' in after.link[:2]:
        note('Conexión a la nube sin confirmar. Comprueba Site Manager en https://unifi.ui.com/',tone='gold')
    else:
        note('TCP 8883 y HTTPS disponibles. Verifica tu sesión en https://unifi.ui.com/',tone='green')

def check_domain(host,name,port=53):
    """Confirm a positive answer in addition to the deterministic local marker."""
    xid=os.urandom(2)
    labels=b''.join(bytes([len(part)])+part.encode('ascii') for part in name.split('.'))
    query=xid+b'\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00'+labels+b'\x00\x00\x01\x00\x01'
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.settimeout(4)
        sock.connect((host,port))
        sock.sendall(query)
        data=sock.recv(4096)
    if (len(data)<len(query) or data[:2]!=xid or not data[2]&0x80 or data[3]&15 or
        data[4:6]!=b'\0\1' or data[12:len(query)].lower()!=query[12:]):
        raise ValueError(f'No se ha podido resolver {name} desde AdGuard')
    offset=len(query)
    for _ in range(int.from_bytes(data[6:8],'big')):
        while offset<len(data) and 0<data[offset]<64:
            offset+=data[offset]+1
        if offset>=len(data):break
        offset+=2 if data[offset]&0xc0==0xc0 else 1
        if offset+10>len(data):break
        length=int.from_bytes(data[offset+8:offset+10],'big')
        if offset+10+length>len(data):break
        if data[offset:offset+4]==b'\0\1\0\1' and length==4:
            addr=ip.IPv4Address(data[offset+10:offset+14])
            if not (addr.is_unspecified or addr.is_loopback or addr.is_multicast or addr.is_link_local):
                return
        offset+=10+length
    raise ValueError(f'No hay una dirección utilizable para {name}. Comprueba las listas y el proveedor DNS.')

def enable_dns(ssh,host,scopes,before,doctor):
    ucg.execute(ssh,'lan-preview',scopes)
    ucg.execute(ssh,'lan-on',scopes)
    try:
        for tcp in (False,True):probe(host,53,tcp)
        for name in ('example.org','unifi.ui.com'):check_domain(host,name)
        ensure_link(before,doctor())
    except BaseException:
        note('No se ha podido confirmar el DNS desde este ordenador. Retirando las reglas nuevas.',tone='error')
        ucg.execute(ssh,'dns-off')
        raise
    note(f'DNS verificado por UDP y TCP en {host}.',tone='green')
    if len(scopes)>1:
        print('Comprueba cada red adicional desde un cliente conectado a esa red.')
    print('DHCP sigue intacto.')
    for scope in scopes:
        addr,src=scope.split('=')
        print(f'  {src} → {addr.split("/")[0]}')
    if len(scopes)==1 and scopes[0].endswith('/32'):
        print('Modo de prueba. Solo el ordenador elegido tiene acceso. Antes de cambiar DHCP, amplía el alcance.')
    else:
        print('Tras probar cada red, puedes configurar su DNS en UniFi con la IP correspondiente del router.')

def yn(prompt,default=False):
    return choice(prompt,['No','Sí'],default=2 if default else 1)==2

def share_selection(text,nets):
    if text.strip()=='0':return []
    raw=text.split(',')
    if len(raw)>16 or any(v.strip() not in {str(n+1) for n in range(len(nets))} for v in raw):
        raise ValueError('Indica 0 para ninguna o hasta 16 números de LAN separados por comas.')
    result=[str(nets[int(v)-1].network) for v in raw]
    ucg.advertised(result)
    return result

def ts_summary(info, *, proposal=False):
    def yes(v):return 'sí' if v else 'no'
    state={'Running':'conectado','NeedsLogin':'sin vincular','Stopped':'en pausa',
           'NeedsMachineAuth':'pendiente de aprobación','Starting':'conectando','NoState':'iniciando'}
    label='opciones por confirmar' if proposal else state.get(info['state'],'desconocido')
    heading('Tailscale · '+label+' · '+(info['hostname'] or 'nombre automático'))
    detail('Permitir conexiones entrantes',yes(info['incoming']))
    detail('Compartir redes locales',', '.join(info['subnets']) or 'ninguna')
    detail('Ofrecer salida a Internet',yes(info['exit_node']))
    if info['protected']:
        note('Se conservan el DNS, las rutas y las reglas de UniFi. Tailscale SSH desactivado.',tone='muted')
    else:
        note('Hay ajustes externos. Revisa el nodo antes de hacer cambios.',tone='gold')


def status_line(line):
    """Only colour recognised states. Never infer success from an unknown message."""
    tone='plain'
    if re.fullmatch(r'ucgf-\S+ failed / \S+',line):
        tone='error'
    elif ('sin confirmar' in line or line.startswith(('· Revisa ', '· El certificado HTTPS caduca ',
            '· Tailscale · NeedsLogin', '· Tailscale · Stopped')) or
            re.fullmatch(r'ucgf-\S+ inactive / \S+',line)):
        tone='gold'
    elif (line in ('· AdGuard Home · bloqueo UDP y TCP verificado · panel privado HTTP 401',
                   '· Reglas DNS verificadas en todas las redes elegidas', '· Tailscale · Running',
                   '· Actualizaciones cada 24 horas · active') or
          re.fullmatch(r'ucgf-\S+ active / enabled',line)):
        tone='green'
    elif re.fullmatch(r'(?:udp|tcp) [0-9.]+(?:%[a-zA-Z0-9_.-]+)?:[0-9]+',line):
        tone='muted'
    print(ink(line,tone))

def display_status(output, *, preparing=False):
    """Render a successful status check. Keep unknown lines and warnings visible."""
    for line in output.splitlines():
        if preparing and line in ('ucgf-dns.service inactive / disabled',
                                  '· Actualizaciones de aplicaciones en modo manual'):
            # At this point neither the DNS rules nor the update policy has been applied.
            continue
        if re.fullmatch(r'UCG_LINK=(yes|unknown) (yes|unknown) (?:[0-9a-f]{64}|unknown) (?:[0-9a-f]{64}|unknown)',line):
            tcp,web=line.partition('=')[2].split()[:2]
            status_line('Conexión TCP 8883 · '+('detectada' if tcp=='yes' else 'sin confirmar')+
                  ' · HTTPS · '+('correcto' if web=='yes' else 'sin confirmar'))
            continue
        if preparing and re.fullmatch(r'(?:udp|tcp) [0-9.]+(?:%[a-zA-Z0-9_.-]+)?:[0-9]+',line):
            # Show individual socket bindings only in diagnostics.
            continue
        if line.startswith('{'):
            try:info=ucg.ts_info(line)
            except ValueError:pass
            else:
                if not (preparing and info['state']=='NeedsLogin' and info['protected']
                        and not info['subnets'] and not info['exit_node'] and not info['incoming']):
                    ts_summary(info)
                continue
        if line.startswith('[{'):
            try:
                networks=json.loads(line)
                validate_dns(networks)
                pairs=[]
                for row in networks:
                    addr=ucg.lan(row['addr'])
                    target=row.get('target',str(addr.ip))
                    route='' if target==str(addr.ip) else ' · AdGuard en '+target
                    pairs.append(f"  {ucg.source(row['src'],addr)} → {addr.ip}"+route)
            except ValueError:pass
            else:
                heading('Orígenes configurados para DNS en el puerto 53')
                print(*pairs,sep='\n')
                continue
        status_line(line)


def wizard_status(ssh, *, preparing=False):
    print(ink('  Comprobando los servicios instalados…','accent'),flush=True)
    ucg.execute(ssh,'status',status_view=lambda output:display_status(output,preparing=preparing))


def ts_proposal(facts,host,info,new):
    name=node_name('unifi-gateway' if new else info['hostname'])
    note('Permitir entradas deja que los equipos autorizados por tu política de Tailscale inicien conexiones.')
    note('Para compartir redes o servir de salida hay que permitirlas. No se abre ningún puerto en la WAN.')
    incoming=yn('¿Permitir conexiones entrantes de Tailscale?',info['incoming'])
    selected=[]
    exit_node=False
    if incoming:
        if yn('¿Compartir alguna red local con Tailscale?',bool(info['subnets'])):
            nets=networks(facts,host)
            describe(facts,nets)
            current=[str(i+1) for i,a in enumerate(nets) if str(a.network) in info['subnets']]
            default=','.join(current) if len(current)==len(info['subnets']) else ''
            selected=ask_valid('Números de red separados por comas o 0 para ninguna',default or '0',
                               lambda raw:share_selection(raw,nets))
        exit_node=yn('¿Ofrecer el gateway como nodo de salida a Internet?',info['exit_node'])
    wanted=dict(info,hostname=name,subnets=selected,exit_node=exit_node,incoming=incoming)
    heading('Configuración propuesta')
    if new:print('El nodo se vinculará cuando apruebes el enlace de Tailscale.')
    ts_summary(wanted,proposal=True)
    if not new and wanted==info:
        print('Las opciones ya coinciden.')
        return
    if info['subnets'] or info['exit_node']:
        note('Esta selección sustituirá los anuncios actuales, incluidos los que hayas omitido.',tone='gold')
    if selected or exit_node:
        note('Revisa los permisos, posibles redes solapadas y Site Magic. Una política de aprobación automática puede activar los anuncios inmediatamente.',tone='gold')
    if exit_node:
        note('Otros equipos autorizados podrán salir a Internet con la IP pública de este gateway.',tone='gold')
    word='ANUNCIAR' if selected or exit_node else 'APLICAR'
    if ask('Para confirmar escribe '+word)!=word:
        print('Cancelado. Se conserva la configuración anterior.')
        return
    return wanted


def apply_ts_proposal(run,facts,wanted,new):
    name=wanted['hostname']
    incoming=wanted['incoming']
    exit_node=wanted['exit_node']
    selected=wanted['subnets']
    if new:ts_login(run,name)
    options=['--hostname',name]
    if incoming:options.append('--allow-incoming')
    if exit_node:options.append('--exit-node')
    for subnet in selected:options+=['--subnet',subnet]
    run('ts-options',*options)
    if selected or exit_node:
        print('Comprueba las aprobaciones en https://login.tailscale.com/admin/machines y prueba desde fuera de tu LAN.')
    if selected and REGISTRY.has(facts.apps,'adguard','tailscale'):
        print('Si usas la IP del gateway como DNS remoto, revisa «DNS de Tailscale con AdGuard» en mantenimiento.')


def ts_advanced(run,facts,host,info,new):
    wanted=ts_proposal(facts,host,info,new)
    if wanted is not None:
        apply_ts_proposal(run,facts,wanted,new)


def ts_login(run,name):
    note('Si aparece el aviso «netfilter=off», es el modo previsto. UniFi gestiona el cortafuegos.')
    note('Abre el enlace privado de esta terminal y autoriza el nodo. No compartas el enlace.',tone='gold')
    run('login','--hostname',name)

def initial_node():
    return dict(state='NeedsLogin',hostname='unifi-gateway',incoming=False,subnets=[],exit_node=False,protected=True)


def vendor_updates(apps,registry=None):
    return bool({'adguard','tailscale'}.intersection((registry or REGISTRY).members(apps)))


@dataclass
class AdGuardStep:
    options: list[str]
    scopes: list[str]

    @classmethod
    def collect(cls,apps,facts,host,registry):
        if not facts.gateway_python:
            raise ValueError('El panel requiere Python 3.9 o posterior en el gateway')
        return cls(*adguard_settings(facts,host,profile=apps,registry=registry))

    def show(self):
        origins=[s.split('=')[1].removesuffix('/32') for s in self.scopes]
        panel=self.options[self.options.index('--panel-from')+1]
        detail('Filtrar DNS',', '.join(origins) or 'Solo en el router')
        detail('Acceso al panel',', '.join(n.removesuffix('/32') for n in panel.split(',')))
        if self.scopes:
            note('Se filtrarán las consultas al puerto 53 del router para esos equipos.',tone='muted')
        note('Guarda la contraseña de admin al terminar. Solo aparece una vez.',tone='gold')


@dataclass
class TailscaleStep:
    link_name: str = ''
    advanced: dict | None = None

    @classmethod
    def collect(cls,apps,facts,host,registry):
        initial=initial_node()
        note('Pulsa Intro y aprueba el enlace de '+initial['hostname']+' al terminar.',tone='muted')
        labels=['Dejar sin vincular','Vincular al terminar · sin compartir redes']
        if facts.gateway_python:labels.append('Opciones avanzadas · nombre, redes y nodo de salida')
        mode=choice('¿Quieres conectar tu cuenta?',labels,default=2)
        if mode==1:return cls()
        if mode==2:return cls(initial['hostname'])
        app_heading(apps,'tailscale',advanced=True,registry=registry)
        proposal=ts_proposal(facts,host,initial,True)
        if proposal is not None:return cls(proposal['hostname'],proposal)

    def show(self):
        if not self.link_name:
            note('Quedará instalado, sin vincular.')
            return
        detail('Vincular al terminar',self.link_name)
        if self.advanced:
            detail('Entradas','sí' if self.advanced['incoming'] else 'no')
            detail('Redes',', '.join(self.advanced['subnets']) or 'ninguna')
            detail('Salida a Internet','sí' if self.advanced['exit_node'] else 'no')
        else:
            note('Sin conexiones entrantes, redes compartidas ni nodo de salida.',tone='muted')

    def link(self,run,facts):
        if self.advanced:
            apply_ts_proposal(run,facts,self.advanced,True)
        else:
            ts_login(run,self.link_name)


@dataclass
class LocalStep:
    service: LocalService
    answers: dict

    @classmethod
    def collect(cls,service,apps,facts,registry):
        if not facts.gateway_python:
            raise ValueError('Esta aplicación requiere Python 3.9 o posterior en el gateway.')
        answers=service.settings({})
        note(service.card.description,tone='muted')
        for advanced in (False,True):
            questions=[q for q in service.questions if q.advanced==advanced]
            if not questions:continue
            if advanced:
                if choice('Configuración',['Usar los valores recomendados','Opciones avanzadas'])==1:break
                app_heading(apps,service.card.key,advanced=True,registry=registry)
            for q in questions:
                ids,labels=zip(*q.choices)
                answers[q.key]=ids[choice(q.title,labels,ids.index(q.default)+1)-1]
        return cls(service,service.settings(answers))

    def show(self):
        for q in self.service.questions:
            detail(q.title,dict(q.choices)[self.answers[q.key]])
        note('Servicio local sin acceso a la red. Se actualiza con el gestor.',tone='muted')


# Network integrations have their own dialogs. Local services share the form above.
STEPS={'adguard':AdGuardStep,'tailscale':TailscaleStep}


@dataclass
class Setup:
    """One result per selected application. Collecting answers never logs in or installs."""
    apps: str
    registry: Registry
    steps: dict = field(default_factory=dict)

    @property
    def local_options(self):
        settings={k:step.answers for k,step in self.steps.items() if k in self.registry.local}
        return ['--app-settings',json.dumps(settings,separators=(',',':'))] if settings else []

    @property
    def options(self):
        return (self.steps['adguard'].options if 'adguard' in self.steps else []) + self.local_options

    @property
    def scopes(self):
        return self.steps['adguard'].scopes if 'adguard' in self.steps else []

    @property
    def link_name(self):
        return self.steps['tailscale'].link_name if 'tailscale' in self.steps else ''

    @property
    def advanced(self):
        return self.steps['tailscale'].advanced if 'tailscale' in self.steps else None

    def summary(self, *, updates=True, preview=False):
        heading('Revisa tu selección', 'VISTA PREVIA' if preview else 'ANTES DE INSTALAR')
        for key,step in self.steps.items():
            note(self.registry.labels[key],tone='title')
            step.show()
        print()
        note('Se mantienen la WAN, el DNS del router y DHCP.')
        if updates and vendor_updates(self.apps,self.registry):
            note('Actualizaciones estables automáticas cada 24 h.',tone='muted')
        if preview:note('Demostración sin cambios. No se descargará ni instalará nada.',tone='gold')
        return ask('Escribe INSTALAR para continuar')=='INSTALAR'

    def link(self, run, facts):
        if not self.link_name:return
        app_heading(self.apps,'tailscale',registry=self.registry)
        self.steps['tailscale'].link(run,facts)


def configure(apps,facts,host,*,registry=REGISTRY,first_heading=False):
    """The router, the SSH client and the local preview share the same sequence."""
    plan=Setup(apps,registry)
    for position,key in enumerate(registry.members(apps)):
        if position or not first_heading:app_heading(apps,key,registry=registry)
        if key in registry.local:
            step=LocalStep.collect(registry.local[key],apps,facts,registry)
        else:
            step=STEPS[key].collect(apps,facts,host,registry)
        if step is None:
            note('Se ha cancelado la instalación. No se ha aplicado ningún cambio.')
            return None
        plan.steps[key]=step
    return plan


def preview_setup(three=False):
    brand('VISTA PREVIA',preview=True)
    registry=Registry((SAMPLE_SERVICE,)) if three else REGISTRY
    apps=catalog(registry)
    if apps is None:return
    demo=ucg.Facts('arm64',{'10.73.0.1/24':['br0'],'10.73.10.1/24':['br10']},set(),False,
                   apps=apps,peer='10.73.0.2',
                   zones={'br0':'UBIOS_LAN_LOCAL_USER','br10':'UBIOS_CUSTOM1_LOCAL_USER'},
                   neighbours=('br0 10.73.0.2','br0 10.73.0.3','br10 10.73.10.7'))
    note('Redes y equipos de ejemplo. Intro acepta la opción entre corchetes.',tone='muted')
    plan=configure(apps,demo,'10.73.0.1',registry=registry)
    if plan and plan.summary(preview=True):
        note('En el router empezarían la descarga y las comprobaciones.')
        if plan.link_name:note('Tailscale te pediría aprobar un enlace privado.')
    note('Fin de la vista previa. No se han hecho cambios.')


def tailscale(run,facts,host,existing=False):
    initial=initial_node()
    if existing and not facts.ts_options:
        print('Para configurar Tailscale actualiza primero el instalador del gateway y comprueba Python 3.')
        return
    info=run('ts-info') if existing else initial
    if existing:ts_summary(info)
    if info['state']=='NeedsLogin':
        choices=['Dejar sin vincular','Vincular ahora sin anunciar rutas ni permitir entradas']
        if facts.gateway_python:choices.append('Vincular y elegir las opciones avanzadas')
        else:print('Las opciones avanzadas requieren Python 3.9 o posterior en el gateway.')
        mode=choice('Tailscale',choices)
        if mode==2:ts_login(run,node_name('unifi-gateway'))
        elif mode==3:ts_advanced(run,facts,host,initial,True)
        return
    if info['state']=='Stopped':
        if info['protected'] and yn('¿Reanudar Tailscale con las opciones indicadas?'):
            if info['exit_node'] or info['subnets']:
                if ask('Para reactivar los anuncios escribe ANUNCIAR')!='ANUNCIAR':return
            run('ts-resume')
        return
    if info['state']!='Running':
        print('Espera a que el nodo esté conectado y revisa https://login.tailscale.com/admin/machines.')
        return
    mode=choice('Opciones de este nodo',['Conservar la configuración','Cambiar nombre, entradas, redes o nodo de salida',
                                        'Retirar todos los anuncios y bloquear entradas','Pausar el nodo sin desvincularlo'])
    if mode==4:
        if ask('Para desconectar el nodo de Tailscale escribe PAUSAR')=='PAUSAR':run('ts-pause')
    elif mode==3:
        if ask('Para retirar las rutas y bloquear entradas escribe RETIRAR')=='RETIRAR':run('routes')
    elif mode==2:
        if not info['protected']:raise ValueError('El nodo tiene preferencias externas que requieren revisión manual.')
        ts_advanced(run,facts,host,info,False)


def remote_dns(run):
    note('Solo para clientes de Tailscale que consultan el puerto 53 de la IP de gestión del gateway.')
    note('Comprueba primero la subred en Tailscale. El DNS de la cuenta y el de UniFi se mantienen.')
    choice_id=choice('DNS de Tailscale con AdGuard',[
        'Consultar estado','Activar filtrado por Tailscale','Retirar este filtrado','Volver sin cambios'])
    if choice_id==4:return
    if choice_id==1:
        run('tsdns-status')
        return
    note('Esta operación puede reiniciar Tailscale unos segundos. Hazla desde la LAN.',tone='gold')
    if choice_id==2:
        print('Se verificarán la red anunciada y el grupo del proceso. Solo se redirige el DNS de ese proceso al gateway.')
    word='FILTRAR' if choice_id==2 else 'RETIRAR'
    if ask('Para confirmar escribe '+word)==word:
        run('tsdns-on' if choice_id==2 else 'tsdns-off')

def maintenance_choice(facts,offline,can_activate):
    """Return one menu selection. Rendering it never invokes a service."""
    print()
    note('Hay una instalación de '+REGISTRY.label(facts.apps)+'.',tone='green')
    menu=[('Estado y diagnóstico','status',''),('Reparar después de un reinicio o actualización','repair','REPARAR')]
    if not facts.custom:
        if not offline:menu.append(('Actualizar conservando selección y datos','update','ACTUALIZAR'))
        menu.extend([('Volver a la versión anterior','rollback','VOLVER'),
                     ('Desinstalar y conservar datos','uninstall','DESINSTALAR')])
        if REGISTRY.has(facts.apps,'adguard'):menu.append(('Retirar las reglas DNS del puerto 53','dns-off','RETIRAR'))
    if REGISTRY.has(facts.apps,'tailscale'):menu.append(('Configuración de Tailscale','ts',''))
    if not facts.custom and can_activate and REGISTRY.has(facts.apps,'adguard'):menu.append(('Activar el DNS de las redes ya configuradas','activate',''))
    if not facts.custom and facts.updates and vendor_updates(facts.apps):menu.append(('Actualizar aplicaciones y elegir frecuencia','apps',''))
    if not facts.custom and REGISTRY.has(facts.apps,'adguard','tailscale') and facts.tsdns:
        menu.append(('DNS de Tailscale con AdGuard','tsdns',''))
    if offline:note('Para actualizar el gestor usa el instalador de la versión nueva.',tone='muted')
    if REGISTRY.has(facts.apps,'adguard') and facts.panel_access:
        menu.append(('Acceso al panel de AdGuard','panel-access',''))
    menu.append(('Salir','exit',''))
    sections = {1:'GESTOR'}
    for idx,(_,action,_) in enumerate(menu,1):
        if action in ('dns-off','ts','activate','apps','tsdns','panel-access'):
            sections[idx]='APLICACIONES Y RED'
            break
    return menu[choice('¿Qué quieres hacer?',[m[0] for m in menu],sections=sections)-1]


def maintenance(ssh,run,facts,host,offline=False,dns_setup=None):
    label,act,word=maintenance_choice(facts,offline,bool(dns_setup))
    if act=='exit':return
    if act=='panel-access':return change_panel(ssh,facts)
    if act=='activate':return dns_setup()
    if act=='tsdns':
        remote_dns(run)
        ensure_link(facts,run('doctor'))
        return
    if act=='apps':
        selected=choice('Actualizaciones de los componentes instalados',
            ['Buscar versiones sin instalar','Instalar versiones estables ahora','Automáticas cada 24 horas','Solo manuales','Volver sin cambios'])
        if selected==5:return
        if selected==2 and ask('Puede haber una interrupción breve. Para continuar escribe ACTUALIZAR')!='ACTUALIZAR':return
        run(('updates-check','updates-apply','updates-on','updates-off')[selected-1])
        if selected==2:
            run('status')
            ensure_link(facts,run('doctor'))
        return
    if act=='ts':
        tailscale(run,facts,host,True)
        ensure_link(facts,run('doctor'))
        return
    if act in ('update','repair','rollback'):
        note('Los servicios pueden reiniciarse. Usa la consola desde la red local y espera a que termine la operación.',tone='gold')
    if act in ('uninstall','dns-off','rollback'):
        note('Comprueba primero el DNS alternativo de los clientes. Volver atrás recupera también los ajustes de AdGuard de la copia anterior.',tone='gold')
    if word and ask(f'{label}. Para confirmar escribe {word}')!=word:return
    run(act)
    if act not in ('status','uninstall'):
        run('status')
        ensure_link(facts,run('doctor'))

@ucg.interactive(brief=True)
def wizard(host,port,apps,ssh):
    def run(*args):
        if args==('status',):return wizard_status(ssh)
        return ucg.main(['--host',host,'--ssh-port',port,'--apps',apps,*args],connection=ssh)
    facts=run('doctor')
    if facts.existing:
        return maintenance(ssh,run,facts,host)
    plan=configure(apps,facts,host)
    if plan is None:return
    opts,scopes=plan.options,plan.scopes
    run('plan',*opts)
    if not plan.summary(updates=facts.gateway_python):
        print('Cancelado antes de instalar.')
        return
    stage(1,'Descarga, verificación y prueba aislada')
    run('trial',*plan.local_options)
    stage(2,'Instalación y comprobación de los servicios')
    password=secrets.token_urlsafe(21) if REGISTRY.has(apps,'adguard') else None
    try:
        ucg.generated_password=password
        run('install',*opts)
    finally:
        ucg.generated_password=None
    if password:
        heading('Nueva cuenta de AdGuard Home · admin')
        detail('Contraseña',password)
        note('Guárdala ahora. Esta contraseña solo se muestra una vez.',tone='gold')
    wizard_status(ssh,preparing=True)
    ensure_link(facts,run('doctor'))
    stage(3,'Actualizaciones y opciones de red')
    if facts.gateway_python and vendor_updates(apps):run('updates-on')
    if REGISTRY.has(apps,'adguard'):
        heading('AdGuard Home','COMPROBACIÓN DEL PANEL')
        verify_https(ssh,host)
        if scopes:enable_dns(ssh,host,scopes,facts,lambda:run('doctor'))
    if REGISTRY.has(apps,'tailscale'):
        plan.link(run,facts)
        ensure_link(facts,run('doctor'))
    note('Instalación verificada. Puedes volver a ejecutar este mismo asistente para mantenimiento.',tone='green')

def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args:
        if args in (['--demo-asistente'],['--demo-asistente','3']):
            return preview_setup(len(args)>1)
        if args == ['--demo-menu']:
            brand('VISTA PREVIA',preview=True)
            demo=ucg.Facts('arm64',{},set(),True,updates=True,tsdns=True,panel_access=True)
            label,_,_=maintenance_choice(demo,offline=True,can_activate=False)
            detail('Opción',label)
            note('Fin de la vista previa. No se han hecho cambios.')
            return
        if args == ['--demo-panel']:
            brand('VISTA PREVIA',preview=True)
            note('Redes y equipos de ejemplo. Prueba ? y después 1,E3.')
            demo = ucg.Facts('arm64', {'10.73.0.1/24':['br0'], '10.73.10.1/24':['br10']}, set(), True,
                zones={'br0':'UBIOS_LAN_LOCAL_USER', 'br10':'UBIOS_CUSTOM1_LOCAL_USER'},
                neighbours=('br0 10.73.0.2','br0 10.73.0.3','br10 10.73.10.7'))
            panel_prompt(demo,ucg.lan('10.73.0.1/24'),current='10.73.0.2/32')
            note('Fin de la vista previa. No se han hecho cambios.')
            return
        if args in (['--demo'],['--demo','20']):
            return preview_catalog(len(args)>1)
        if args in (['--help'],['-h']):
            print('Uso · instalar.sh [--demo [20] | --demo-asistente [3] | --demo-panel | --demo-menu]')
            print('Con --demo-asistente recorres la configuración completa sin instalar.')
            print('Con --demo-menu puedes elegir una opción de mantenimiento sin ejecutarla.')
            print('Con --demo-panel eliges equipos y redes ficticias para la web de AdGuard.')
            print('Sin opciones abre el asistente. --demo muestra el selector sin acceder al router.')
            print('Con --demo 20 se añaden fichas de ejemplo hasta llegar a veinte.')
            return
        raise ValueError('Opción desconocida. Usa --demo o --demo 20 para probar el selector sin instalar.')
    os.umask(0o077)
    brand('DESDE EL ORDENADOR')
    print('Guarda una copia de UniFi y conserva acceso local y un DNS alternativo. Necesitas SSH de la consola.')
    for tool in ('ssh','curl'):
        if not shutil.which(tool): raise ValueError('Falta '+tool)
    host,port=endpoint(ask('IP del gateway (puedes añadir el puerto SSH tras la IP, por ejemplo 192.168.1.1:2222)',suggest()))
    note('Si ya hay una instalación, se abrirá el mantenimiento.')
    apps=catalog()
    if apps is None:return
    with session(host,port) as ssh:
        wizard(host,port,apps,ssh)

if __name__=='__main__':
    try: main()
    except (KeyboardInterrupt,EOFError):
        sys.exit('\nOperación interrumpida. Si ya habías confirmado, vuelve a ejecutar el asistente para comprobar el estado.')
    except sp.CalledProcessError as e:
        if e.returncode==255:sys.exit('No se pudo mantener la conexión SSH. Revisa IP, puerto, huella y acceso a la consola.')
        sys.exit('Se ha detenido el asistente. Revisa el último mensaje. Si quedó una instalación, entra de nuevo y elige Estado o Reparar.')
    except (OSError,ValueError,RuntimeError,sp.SubprocessError,ucg.tarfile.TarError,http.client.HTTPException) as e:
        sys.exit(ink(f'Asistente detenido · {e}','error',stream=sys.stderr))
