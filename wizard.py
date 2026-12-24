#!/usr/bin/env python3
"""UniFi Gateway wizard for the admin computer."""
from __future__ import annotations
from contextlib import contextmanager
from dataclasses import dataclass, field
import hashlib
import io
from contextlib import redirect_stdout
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
from gateway.lan import dhcp_records, probe, validate as validate_dns

from compat import OS_VERSION, NETWORK_VERSION, NETWORK_APPS, REGISTRY, Registry, LocalService, SAMPLE_SERVICE, BUILTINS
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
    next_page()
    apps=registry.members(profile)
    position=apps.index(key)+1
    title=registry.labels[key]+(' · Advanced' if advanced else '')
    heading(title, 'App setup' if len(apps)==1 else f'App {position} of {len(apps)}')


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


@contextmanager
def screen():
    """Keep the first four lines above the scrolling area and restore the shell."""
    size = shutil.get_terminal_size((80,24))
    pinned = selector.visual_terminal() and size.lines >= 15 and size.columns >= 44
    if not pinned or selector.reserved_rows:
        yield
        return
    try:
        selector.reserved_rows = 4
        print(f'\033[2J\033[5;{size.lines}r\033[H',end='',flush=True)
        yield
    finally:
        selector.reserved_rows = 0
        print('\0337\033[r\0338',end='',flush=True)


def next_page():
    if selector.reserved_rows:
        print('\033[5;1H\033[J',end='',flush=True)


def actions(primary, secondary='Cancel', *, safe_default=False):
    """Choose one of two visible actions. Plain terminals use explicit numbers."""
    with selector.keyboard() as fd:
        if fd is None:
            print()
            note(f'1  {primary}      2  {secondary}',tone='accent')
            return input('  Choose [2] > ').strip()=='1'
        print()
        active=1 if safe_default else 0
        previous=0
        while True:
            if previous:
                print(f'\r\033[{previous}A\033[J',end='')
            buttons=[]
            for index,label in enumerate((primary,secondary)):
                text=(' › ' if index==active else '   ')+label+'  '
                buttons.append(ink(text,'band' if index==active else 'muted'))
            if len(primary)+len(secondary)+14<=width():
                print('  '+'  '.join(buttons))
                previous=1
            else:
                print('  '+'\n  '.join(buttons))
                previous=2
            print(ink(selector.fit('  ← → Choose   Enter Select',width()),'muted'),end='',flush=True)
            command=selector.read_command(fd,8)
            if command in ('UP','DOWN','TAB'):
                active=1-active
            elif command in ('q','quit',''):
                print()
                return not command and active==0


def continue_menu():
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return False
    return actions('Main menu','Exit')


def return_to_catalog(result):
    """Refresh immediately after deletion. Keep other results visible until dismissed."""
    return result in ('removed','purged') or (result=='again' and continue_menu())


def brand(where, installed=False, *, preview=False):
    print()
    version = 'UniFi App Store · '+ucg.VERSION
    right = 'LOCAL MENU' if installed else where
    platform = ('UniFi OS '+OS_VERSION+'   /   Network '+NETWORK_VERSION if preview else 'Gateway compatibility check')
    if width() >= 9 + max(len(platform),len(version)+len(right)+2):
        logo = ink('  █   █','accent')
        print(logo+'  '+ink(version)+' '*(width()-9-len(version)-len(right))+ink(right,'accent'))
        print(ink('  ▀▄▄▄▀','accent')+'  '+ink(platform,'muted'))
    else:
        if selector.reserved_rows:pair('  █   █  '+version,'','title')
        else:pair('  '+version,right,'title')
        note(('▀▄▄▄▀  ' if selector.reserved_rows else '')+platform,tone='muted')
    print(ink('  '+'─'*(width()-2),'rule'))
    if preview:
        note('Local preview. No gateway connection or changes.',tone='muted')
    elif installed:
        note('Use the arrows to move and Enter to select.',tone='muted')
    else:
        note('Back up UniFi first. Console changes may affect your warranty.',tone='gold')


def show_platform(facts):
    if not getattr(facts,'os_version',''):return
    label=f'UniFi OS {facts.os_version}  /  Network {facts.network_version}  ·  {facts.compatibility}'
    if selector.reserved_rows:
        print('\0337\033[3;10H\033[K'+ink(selector.fit(label,width()-9),'muted')+'\0338',end='',flush=True)
    else:
        note(label,tone='muted')


def option(i, label, active=False, digits=1):
    number = str(i).rjust(digits)
    code = ink(' '+number+' ','band' if active else 'accent')
    style = 'title' if active else 'plain'
    prefix = '  '+code+' '
    rows = textwrap.wrap(label, width()-digits-5, break_on_hyphens=False, break_long_words=False)
    for n,row in enumerate(rows):
        print((prefix if not n else ' '*(digits+5))+ink(row,style))


def stage(number, label):
    next_page()
    badge = f' {number} of 3 '
    print()
    lines = textwrap.wrap('· '+label, width()-len(badge)-2, break_on_hyphens=False)
    for i,line in enumerate(lines):
        lead = ink(badge,'band') if i==0 else ' '*len(badge)
        print('  '+lead+ink(line,'title'),flush=True)


def catalog(registry=REGISTRY):
    return selector.catalog(ink,registry.cards,registry=registry,single=True)


def preview_catalog(large=False):
    """Rehearse the same checkbox UI without looking for a gateway or credentials."""
    from compat import APPLICATIONS, App
    brand('PREVIEW',preview=True)
    apps=APPLICATIONS
    if large and len(apps)<20:
        note('Demo entries are examples. Try /vpn, n, p or / to show all.')
        apps+=tuple(App(f'demo{i}',f'Demo {i:02d}','Example','0.0',
                        'Sample app for exploring the catalog.')
                    for i in range(1,21-len(apps)))
    names=selector.catalog(ink,apps,preview=True,single=True)
    if names:
        heading('Selected '+str(len(names))+' of '+str(len(apps)))
        for name in names:
            note('✓ '+name,tone='green')
    note('Preview complete. No changes were made.')


def ask(prompt, default=''):
    line=prompt+(f' [{default}]' if default else '')+' > '
    if len(line)+2 > width() and sys.stdout.isatty():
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
            note(str(exc).rstrip('.')+'. Try again or press Ctrl+C to cancel.',tone='gold')

def node_name(default):
    def parse(name):
        if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',name):
            raise ValueError('Use 1 to 63 lowercase letters, digits or hyphens. Start and end with a letter or digit.')
        return name
    return ask_valid('Tailscale device name',default,parse)

def choice(prompt, labels, default=1, *, sections=None):
    heading(prompt)
    selected = selector.menu_picker(labels, default, sections or {}, ink)
    if selected is not None:
        return selected
    for i,label in enumerate(labels,1):
        if sections and i in sections:
            print()
            if sections[i]:note(sections[i],tone='muted')
        option(i,label,i==default,len(str(len(labels))))
    while True:
        reply=ask('Choose',str(default))
        if reply in [str(i) for i in range(1,len(labels)+1)]:
            return int(reply)
        note('Enter a number from the list.',tone='gold')

def endpoint(text):
    host,sep,port=text.partition(':')
    address=ip.IPv4Address(host)
    if not any(address in n and address not in (n.broadcast_address,n.network_address) for n in ucg.PRIVATE):
        raise ValueError('Use the private IPv4 address of your console')
    if not sep: port='22'
    if not re.fullmatch('[1-9][0-9]{0,4}',port) or int(port)>65535:
        raise ValueError('Enter the IP by itself or with a valid SSH port')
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
        raise ValueError('The management IP does not identify a unique local UniFi LAN. Check the interfaces before installing AdGuard.')
    return [main,*sorted([a for a in permitted if a!=main],key=lambda a:int(a.ip))]

def selection(text,available):
    numbers=text.split(',')
    if len(numbers)>16 or any(x.strip() not in {str(n+1) for n in range(len(available))} for x in numbers):
        raise ValueError('Enter up to 16 network numbers separated by commas')
    selected=[available[int(x)-1] for x in numbers]
    if available[0] not in selected:
        raise ValueError('Include network 1 so the wizard can verify the dashboard and DNS.')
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
        raise ValueError('Check the management LAN. It must be active and outside the guest zone.')
    available = [primary] + sorted((a for a in available if a != primary), key=lambda a:int(a.ip))
    heading('Web dashboard access', 'AdGuard Home')
    note('Dashboard access is independent of DNS filtering.',tone='muted')
    if current:
        detail('Current',panel_access.describe(current),'green')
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
    note('Enter network numbers or IP addresses separated by commas.')
    if current:note('all  All eligible local networks, including guests where UniFi permits.',tone='gold')
    if codes:
        note('?  Show detected devices and their codes E1, E2…', tone='accent')
    note('Access follows the device IP. Reserve it in UniFi.',tone='muted')
    default = 'keep' if current else peer
    while True:
        raw = ask('Dashboard access', default)
        if current and raw == 'keep':
            return None
        if raw == '?' and codes:
            for code,addr in codes.items():
                print('  '+ink(f'{code:>4}','accent')+f'   {addr:<15}  '+ink(clients[ip.IPv4Address(addr)],'muted'))
            continue
        try:
            if current and raw=='all':
                policy=panel_access.encode(facts,primary,'local')
                note('Dashboard access · '+panel_access.describe(policy),tone='gold')
                return 'local'
            values = ','.join(codes.get(item.strip().upper(),item.strip()) for item in raw.split(','))
            selected = panel_access.selection(values, available)
            if not current and not any(ip.IPv4Address(peer) in n for n in selected):
                raise ValueError(f'Include your device ({peer}) or its network to verify the initial installation')
            sources = ','.join(str(n) for n in selected)
            policy = panel_access.encode(facts,primary,sources)
        except ValueError as exc:
            note(str(exc) + '. Try again or press Ctrl+C to cancel.',tone='gold')
            continue
        note('Selected access · ' + panel_access.describe(policy),tone='green')
        if any(n.prefixlen < 32 for n in selected):
            note('Current and future devices on these networks can reach the sign-in page.',tone='gold')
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
        note('The dashboard already allows these sources.')
        return
    note('This replaces the current list. Omitted IPs will lose dashboard access.',tone='gold')
    note('Only the HTTPS dashboard will restart. DNS and users stay unchanged.')
    if not actions('Apply',safe_default=True):
        note('Canceled without changes.')
        return
    ucg.execute(ssh,'panel-set',(hashlib.sha256(raw).hexdigest(),policy))
    note('Dashboard access updated.',tone='green')


def adguard_settings(facts,host,*,profile=None,registry=REGISTRY):
    available=networks(facts,host)
    a=available[0]
    if profile is not None:
        eligible=panel_access.local_networks(facts)
        choices=[n for n in available if n in eligible]
        if a not in panel_access.available(facts):
            raise ValueError('No unique management LAN for the dashboard.')
        if a in choices and len(eligible)<=16:
            note('Choose networks for DNS filtering.',tone='accent')
            labels=[]
            for net in choices:
                dev=facts.addresses[str(net)][0]
                zone=facts.zones[dev].split('_')[1]
                labels.append(f'{net.network}  ·  {zone}  ·  {dev}')
            picked=selector.network_picker(labels,ink)
            if picked is None:return None
            if picked!='advanced':
                chosen=[choices[i] for i in picked]
                opts=['--lan',str(a),'--panel-from','local']
                for net in chosen:
                    if net!=a:opts+=['--extra-lan',str(net)]
                    opts+=['--dns-from',str(net.network)]
                return opts,[f'{net}={net.network}' for net in chosen]
        else:
            note('This site needs a narrower dashboard policy. Choose advanced settings.',tone='gold')
        app_heading(profile,'adguard',advanced=True,registry=registry)
    peer=facts.peer
    if not peer and profile is not None:
        def admin_ip(value):
            peer=str(ip.IPv4Address(value))
            ucg.source(peer,a)
            return peer
        peer=ask_valid(f'Admin device IP on {a.network}','',admin_ip)
    if not peer:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            sock.connect((host,53))
            peer=sock.getsockname()[0]
    try:
        src=ucg.source(peer,a)
    except ValueError as err:
        raise ValueError('Choose a device on the management network.') from err
    heading('Available networks','AdGuard Home')
    note('Choose which of these networks should use DNS filtering.')
    print()
    describe(facts,available)
    while True:
        answer=choice('Who should use AdGuard when querying the router IP?',
                      ['Test on this computer only','All of network 1','Choose multiple networks','Local service and dashboard only, leave port 53 unchanged'])
        if answer not in (2,3) or a.network.prefixlen>=16:break
        note('Management network larger than /16. Choose this computer only or the local service.',tone='gold')
    def selected(raw):
        nets=selection(raw,available)
        for net in nets:ucg.source(str(net.network),net)
        return nets
    chosen=ask_valid('Network numbers, including 1','1',selected) if answer==3 else [a]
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
            raise ValueError('Dashboard access check returned an unexpected response')
    finally:
        c.close()
    detail('Dashboard verified',f'https://{host}:{port}/ · user admin','green')
    note('Local certificate. Check the SHA-256 fingerprint on the gateway before signing in.')

def ensure_link(before,after):
    if not before.link or not after.link:
        raise RuntimeError('Could not compare gateway connectivity.')
    if before.link[2:]!=after.link[2:] or any(a=='yes' and b!='yes' for a,b in zip(before.link[:2],after.link[:2])):
        raise RuntimeError('Gateway connectivity, routes or DNS changed. Check Site Manager before continuing.')
    if 'unknown' in after.link[:2]:
        note('Cloud connection unconfirmed. Check Site Manager at https://unifi.ui.com/',tone='gold')
    else:
        note('TCP 8883 and HTTPS available. Check your session at https://unifi.ui.com/',tone='green')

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
        raise ValueError(f'AdGuard could not resolve {name}')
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
    raise ValueError(f'No usable address for {name}. Check the filters and upstream DNS.')

def dhcp_advice(ssh,scopes):
    """Compare option 6 only for whole LANs the user actually selected."""
    targets=[]
    for scope in scopes:
        if scope=='--shared-listener':continue
        address,_,source=scope.partition('=')
        gateway=ucg.lan(address)
        origin=ip.IPv4Network(source)
        targets.append((str(gateway.ip),str(origin),origin==gateway.network))
    networks=[source for _,source,whole in targets if whole]
    records={}
    if networks:
        try:
            if ssh==[]:
                records=dhcp_records(networks)
            elif ssh:
                # The wizard can run on a Mac. Inspect only the gateway's
                # generated files, even before the first app is installed.
                cmd=ucg.transport(ssh,['python3','-IB','-','dhcp-dns',*networks])
                data=sp.check_output(cmd,input=(ucg.GATEWAY/'lan.py').read_bytes(),
                                     stderr=sp.DEVNULL,timeout=8)
                if len(data)<=16384:records=json.loads(data)
        except (OSError,ValueError,sp.SubprocessError):
            records={}
    result=[]
    for gateway,source,whole in targets:
        if not whole:
            result.append(('device',source.removesuffix('/32'),gateway,[]))
            continue
        entry=records.get(source) if isinstance(records,dict) else None
        name,servers='',None
        if isinstance(entry,list) and len(entry)==2:
            if isinstance(entry[0],str) and re.fullmatch(r'[\w .-]{1,64}',entry[0]):
                name=entry[0].strip()
            if isinstance(entry[1],list) and len(entry[1])<=8 and all(isinstance(s,str) for s in entry[1]):
                try:servers=[str(ip.IPv4Address(s)) for s in entry[1]]
                except ValueError:pass
        label=f'{name} ({source})' if name else source
        status='verify' if servers is None else 'ok' if servers==[gateway] else 'change'
        result.append((status,label,gateway,servers))
    return result


def show_dhcp(ssh,scopes,*,review=False):
    """An advisory only. Never interrupt setup when DHCP cannot be inspected."""
    if not scopes or ssh is None:return
    rows=dhcp_advice(ssh,scopes)
    issues=[r for r in rows if r[0]!='ok']
    if not issues:
        note('DHCP DNS · All selected networks already use their gateway only.',tone='green')
        return
    lines=[]
    width_limit=width()-2
    def add(text,tone='gold'):
        lines.extend((s,tone) for s in textwrap.wrap(text,width_limit,break_on_hyphens=False,break_long_words=False))
    for status,label,gateway,servers in issues:
        if status=='device':
            add(f'Test only · Set DNS on {label} to {gateway}. Leave DHCP unchanged.')
        elif status=='verify':
            add(f'Verify · {label} · Check for {gateway} only.')
        else:
            old=', '.join(servers) or 'no servers'
            add(f'Change · {label} · {old} → {gateway} only.')
    if any(row[0]=='verify' for row in issues):
        add('DHCP settings unconfirmed. Verify DNS on the server for that network.','muted')
    if any(row[0]=='change' for row in issues):
        add('After testing · UniFi Network → Settings → Networks → select network → DNS Server.','plain')
    if review and len(lines)>4:
        note(f'DHCP DNS · Check {len(issues)} of {len(rows)} selections after installation.',tone='gold')
        return
    # Leave space for the one-time password. Long reports get their own
    # pages before the dashboard details on an interactive gateway.
    height=selector.viewport()[1]
    if not review and ssh==[] and selector.reserved_rows and len(lines)>max(1,height-21):
        size=max(1,height-8)
        for start in range(0,len(lines),size):
            next_page()
            heading('AdGuard Home','DHCP DNS')
            note('Read-only check. Test DNS before changing any network.',tone='muted')
            for line,tone in lines[start:start+size]:note(line,tone=tone)
            if selector.menu_picker(['Continue'],1,{},ink) is None:break
        next_page()
        note('DHCP check complete. No DHCP settings changed.',tone='muted')
        return
    detail('DHCP DNS','Read-only check' if review else 'No DHCP settings changed','gold')
    for line,tone in lines:note(line,tone=tone)


def enable_dns(ssh,host,scopes,before,doctor):
    ucg.execute(ssh,'lan-preview',scopes)
    ucg.execute(ssh,'lan-on',scopes)
    try:
        selected=any(str(ucg.lan(s.split('=')[0]).ip)==host for s in scopes)
        if selected:
            for tcp in (False,True):probe(host,53,tcp)
        for name in ('example.org','unifi.ui.com'):check_domain(host,name)
        ensure_link(before,doctor())
    except BaseException:
        note('Cannot verify DNS from this computer. Removing the new rules.',tone='error')
        ucg.execute(ssh,'dns-off')
        raise
    if selected:note(f'DNS verified over UDP and TCP on {host}.',tone='green')
    else:note('Test filtering from each selected network. Management DNS is unchanged.')
    if len(scopes)>1:
        print('Test each additional network from a device connected to it.')
    show_dhcp(ssh,scopes)


def yn(prompt,default=False):
    return choice(prompt,['No','Yes'],default=2 if default else 1)==2

def share_selection(text,nets):
    if text.strip()=='0':return []
    raw=text.split(',')
    if len(raw)>16 or any(v.strip() not in {str(n+1) for n in range(len(nets))} for v in raw):
        raise ValueError('Enter 0 for none or up to 16 LAN numbers separated by commas.')
    result=[str(nets[int(v)-1].network) for v in raw]
    ucg.advertised(result)
    return result

def ts_summary(info, *, proposal=False):
    def yes(v):return 'yes' if v else 'no'
    state={'Running':'connected','NeedsLogin':'not linked','Stopped':'paused',
           'NeedsMachineAuth':'awaiting approval','Starting':'connecting','NoState':'starting'}
    label='settings unconfirmed' if proposal else state.get(info['state'],'unknown')
    heading('Tailscale · '+label+' · '+(info['hostname'] or 'automatic name'))
    detail('Allow incoming connections',yes(info['incoming']))
    detail('Share local networks',', '.join(info['subnets']) or 'none')
    detail('Offer internet access',yes(info['exit_node']))
    if info['protected']:
        note('UniFi DNS, routes and rules stay unchanged. Tailscale SSH is off.',tone='muted')
    else:
        note('External settings detected. Check the node before making changes.',tone='gold')


def status_line(line):
    """Only colour recognised states. Never infer success from an unknown message."""
    tone='plain'
    if re.fullmatch(r'ucgf-\S+ failed / \S+',line):
        tone='error'
    elif ('unconfirmed' in line or line.startswith(('Warning · ', '· Check ', '· HTTPS certificate expires ',
            '· Tailscale · NeedsLogin', '· Tailscale · Stopped')) or
            re.fullmatch(r'ucgf-\S+ inactive / \S+',line)):
        tone='gold'
    elif (line in ('· AdGuard Home · DNS blocking verified over UDP and TCP · private dashboard HTTP 401',
                   '· DNS rules verified on all selected networks', '· Tailscale · Running',
                   '· Updates every 24 hours · active','· App updates every 24 hours · active',
                   '· Manager updates every 24 hours · active') or
          re.fullmatch(r'ucgf-\S+ active / enabled',line)):
        tone='green'
    elif re.fullmatch(r'(?:udp|tcp) [0-9.]+(?:%[a-zA-Z0-9_.-]+)?:[0-9]+',line):
        tone='muted'
    print(ink(line,tone))

def display_status(output, *, preparing=False):
    """Render a successful status check. Keep unknown lines and warnings visible."""
    for line in output.splitlines():
        if preparing and line=='ucgf-dns.service inactive / disabled':
            # The installer applies the DNS rules after this status check.
            continue
        if re.fullmatch(r'UCG_LINK=(yes|unknown) (yes|unknown) (?:[0-9a-f]{64}|unknown) (?:[0-9a-f]{64}|unknown)',line):
            tcp,web=line.partition('=')[2].split()[:2]
            status_line('TCP 8883 · '+('detected' if tcp=='yes' else 'unconfirmed')+
                  ' · HTTPS · '+('OK' if web=='yes' else 'unconfirmed'))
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
                    route='' if target==str(addr.ip) else ' · AdGuard on '+target
                    pairs.append(f"  {ucg.source(row['src'],addr)} → {addr.ip}"+route)
            except ValueError:pass
            else:
                heading('DNS sources configured for port 53')
                print(*pairs,sep='\n')
                continue
        status_line(line)


def wizard_status(ssh, *, preparing=False):
    print(ink('  Checking installed services…','accent'),flush=True)
    def render(output):
        if preparing or not selector.reserved_rows:
            return display_status(output,preparing=preparing)
        with redirect_stdout(io.StringIO()) as capture:
            display_status(output)
        next_page()
        used=0
        for line in capture.getvalue().splitlines():
            cols,lines=selector.viewport()
            count=1+(max(1,len(line))-1)//max(1,cols)
            if used and used+count>lines-5:
                if not actions('Continue','Stop'):break
                next_page()
                used=0
            print(line)
            used+=count
    ucg.execute(ssh,'status',status_view=render)


def sharing_options(facts, info, *, installing=False):
    """Edit a proposal locally. No node or account changes before confirmation."""
    routes = set(info['subnets'])
    labels = {}
    for addr in eligible_lans(facts):
        net = str(addr.network)
        if addr.network.prefixlen < 16:
            continue
        dev = facts.addresses[str(addr)][0]
        zone = facts.zones[dev].split('_')[1]
        kind = {'GUEST':'Guest','LAN':'LAN'}.get(zone,'Local')
        labels.setdefault(net, []).append(f'{net}  ·  {kind}  ·  router {addr.ip}')
    nets = {k:v[0] for k,v in labels.items() if len(v)==1}
    for net in sorted(routes):
        nets.setdefault(net,net+'  ·  saved, check LAN')
    name = info['hostname'] or 'unifi-gateway'
    internet = info['exit_node']
    incoming = info['incoming'] and not (routes or internet)
    link = True
    focus = 0
    warning = ''
    while True:
        required = bool(routes or internet)
        rows = []
        if info['state']=='NeedsLogin' and installing:
            rows.append(('link',link,'Link my account','Open a private link after installation. Turn off to sign in later.'))
        if link:
            for net,label in nets.items():
                rows.append((net,net in routes,'Share '+label,
                    'Access devices on this LAN from outside home. Only share networks you trust.'))
            rows.extend([
                ('exit',internet,'Exit node','Let authorized devices browse the internet through this router.'),
                ('incoming',required or incoming,'Incoming connections'+(' · required' if required else ''),
                 'Let authorized Tailscale devices reach this router. Sharing a LAN or exit node needs this.'),
                ('name',None,'Device name · '+name,'Press Space to rename this router in Tailscale.')])
        rows.append(('continue',None,'Continue','Review the selected options before applying changes.'))
        cols,height = selector.viewport()
        limit = max(20,min(84,cols-2))
        count = max(1,height-12)
        start = max(0,min(focus-count//2,len(rows)-count))
        next_page()
        pair('  Tailscale','OPTIONS','accent')
        if installing:
            note('Review your choices before the router downloads and installs Tailscale.')
        if not nets and link:
            note('No eligible private LANs detected.',tone='gold')
        if len(rows)>count:
            note(f'Option {focus+1} of {len(rows)}',tone='muted')
        print()
        for index,(_,value,label,_) in enumerate(rows[start:start+count],start):
            mark = '   ' if value is None else '[x]' if value else '[ ]'
            line = ('  › ' if index==focus else '    ')+mark+' '+label
            print(ink(selector.fit(line,limit),'band' if index==focus else 'green' if value else 'plain'))
        print()
        action,_,_,help_text = rows[focus]
        note(warning or help_text,tone='gold' if warning else 'plain')
        note('↑ ↓ Move   Space Change   Tab Go to Continue   Enter Select   q Cancel',tone='muted')
        print(ink('  Options > ','accent'),end='',flush=True)
        with selector.keyboard() as fd:
            if fd is None:raise ValueError('Terminal changed. Reopen setup.')
            key=selector.read_command(fd,8)
        warning=''
        if key in ('UP','DOWN'):
            focus=(focus+(1 if key=='DOWN' else -1))%len(rows)
        elif key=='TAB':
            focus=0 if action=='continue' else len(rows)-1
        elif key in ('','SPACE') and action!='continue':
            if action=='link':link=not link
            elif action=='exit':internet=not internet
            elif action=='incoming':
                if required:warning='Turn off LAN sharing and exit node first.'
                else:incoming=not incoming
            elif action=='name':
                next_page()
                heading('Tailscale · Device name')
                name=node_name(name)
            else:routes.symmetric_difference_update([action])
        elif key in ('q','quit'):
            next_page()
            return None
        elif not key:
            if not link:return {}
            try:
                if len(routes)>16:raise ValueError('Select up to 16 networks.')
                ucg.advertised(sorted(routes))
            except ValueError as exc:
                warning=str(exc)
                continue
            next_page()
            return dict(info,hostname=name,subnets=sorted(routes),exit_node=internet,incoming=required or incoming)
        else:
            warning='Select Continue with Enter to review your settings.'


MACHINES='https://login.tailscale.com/admin/machines'


def approval_check(run, wanted):
    """Compare local preferences with the control plane view. Do not infer access."""
    while True:
        next_page()
        heading('Tailscale · Connection check')
        try:
            result=run('ts-check')
        except (ValueError,OSError,sp.SubprocessError):
            note('Could not verify the node. Open Status and diagnostics or update the manager.',tone='gold')
            note(MACHINES)
            return
        actual=result['settings']
        online=actual['state']=='Running' and result['online']
        detail('Account', 'connected' if online else actual['state']+' · connection unconfirmed')
        detail('Device',actual['hostname'] or 'automatic')
        pending=not online
        if actual['state']=='NeedsMachineAuth':
            note('Ask an administrator to approve this device in Machines.',tone='gold')
        if not actual['protected']:
            note('External settings detected. Check DNS, routes and SSH before continuing.',tone='gold')
            pending=True
        if any(actual[k]!=wanted[k] for k in ('hostname','incoming','exit_node')) or set(actual['subnets'])!=set(wanted['subnets']):
            note('Saved options differ. Check Tailscale → Configure account, subnets and exit node.',tone='gold')
            pending=True
        detail('Incoming connections','on' if actual['incoming'] else 'off')
        missing=[]
        for net in sorted(set(wanted['subnets'])|set(actual['subnets'])):
            if net not in actual['subnets']:
                state='not advertised'
            elif online and net in result['primary']:
                state='active · primary'
            else:
                state='advertised · approval or standby unconfirmed'
                missing.append(net)
            detail(net,state)
        exit_pending=actual['exit_node'] and not (online and result['exit_ready'])
        detail('Exit node','off' if not actual['exit_node'] else
               'advertised · approval unconfirmed' if exit_pending else 'available')
        if missing or exit_pending:
            pending=True
            note('Machines → '+actual['hostname']+' → … → Edit route settings',tone='gold')
            if missing:note('Enable the listed subnets. If already enabled, another router may be primary.')
            if exit_pending:note('Enable “Use as exit node”.')
            note('Save your changes. You may need a Tailscale administrator.')
        if pending:note(MACHINES,tone='accent')
        if not pending:note('Connected. The gateway reports the requested settings.',tone='green')
        if actual['exit_node']:
            note('On your phone or computer choose Exit Node → '+actual['hostname']+'.')
        if actual['subnets'] or actual['exit_node']:
            note('Test from another device off Wi-Fi. Access rules and internet connectivity are separate checks.',tone='muted')
        if not pending:return
        if not actions('Check again','Finish'):return


def ts_proposal(facts,host,info,new):
    if selector.reserved_rows:
        wanted=sharing_options(facts,info)
        if not wanted or wanted==info:return
        return confirm_sharing(wanted,info,new)
    name=node_name('unifi-gateway' if new else info['hostname'])
    note('Incoming connections let devices authorized by your Tailscale policy initiate connections.')
    note('Subnet routing and exit nodes require incoming connections. No WAN ports are opened.')
    incoming=yn('Allow incoming Tailscale connections?',info['incoming'])
    selected=[]
    exit_node=False
    if incoming:
        if yn('Share any local networks with Tailscale?',bool(info['subnets'])):
            nets=networks(facts,host)
            describe(facts,nets)
            current=[str(i+1) for i,a in enumerate(nets) if str(a.network) in info['subnets']]
            default=','.join(current) if len(current)==len(info['subnets']) else ''
            selected=ask_valid('Network numbers separated by commas or 0 for none',default or '0',
                               lambda raw:share_selection(raw,nets))
        exit_node=yn('Offer the gateway as an exit node?',info['exit_node'])
    wanted=dict(info,hostname=name,subnets=selected,exit_node=exit_node,incoming=incoming)
    return confirm_sharing(wanted,info,new)


def confirm_sharing(wanted,info,new):
    selected,exit_node=wanted['subnets'],wanted['exit_node']
    heading('Proposed settings')
    if new:print('The node will connect once you approve the Tailscale link.')
    ts_summary(wanted,proposal=True)
    if not new and wanted==info:
        print('These settings already match.')
        return
    if info['subnets'] or info['exit_node']:
        note('This replaces all current advertisements and withdraws any routes you omit.',tone='gold')
    if selected or exit_node:
        note('Check permissions, overlapping networks and Site Magic. Auto-approval can activate routes immediately.',tone='gold')
    if exit_node:
        note('Other authorized devices can use the public IP of this gateway for internet access.',tone='gold')
    if not actions('Advertise' if selected or exit_node else 'Apply',safe_default=True):
        print('Canceled. Previous settings kept.')
        return
    return wanted


def apply_ts_proposal(run,facts,wanted,new):
    name=wanted['hostname']
    incoming=wanted['incoming']
    exit_node=wanted['exit_node']
    selected=wanted['subnets']
    if new:
        try:
            ts_login(run,name)
        except sp.CalledProcessError:
            if not selector.reserved_rows:raise
            note('Sign-in did not finish. The app is installed. Retry in Tailscale → Configure account, subnets and exit node.',tone='gold')
            return
        if selector.reserved_rows:
            note('Approve the link before checking the connection.')
            if not actions('Check connection','Finish'):return
            while run('ts-info')['state']!='Running':
                next_page()
                note('Connection pending. Check device approval for '+name+' in Machines.',tone='gold')
                note(MACHINES)
                note('Sharing options have not been applied.')
                if not actions('Check again','Finish'):return
    options=['--hostname',name]
    if incoming:options.append('--allow-incoming')
    if exit_node:options.append('--exit-node')
    for subnet in selected:options+=['--subnet',subnet]
    run('ts-options',*options)
    if selector.reserved_rows:
        approval_check(run,wanted)
        return
    if selected or exit_node:
        print('Check approvals at https://login.tailscale.com/admin/machines and test from outside your LAN.')


def ts_advanced(run,facts,host,info,new):
    wanted=ts_proposal(facts,host,info,new)
    if wanted is not None:
        apply_ts_proposal(run,facts,wanted,new)


def ts_login(run,name):
    next_page()
    heading('Tailscale · Sign in')
    note('Open the private link below and sign in. This screen waits for Tailscale.')
    note('If your account requires device approval, ask an admin to approve '+name+' in Machines.')
    note(MACHINES,tone='accent')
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
            raise ValueError('The dashboard requires Python 3.9 or later on the gateway')
        settings=adguard_settings(facts,host,profile=apps,registry=registry)
        return cls(*settings) if settings is not None else None

    def show(self):
        origins=[s.split('=')[1].removesuffix('/32') for s in self.scopes]
        panel=self.options[self.options.index('--panel-from')+1]
        detail('Filter DNS',', '.join(origins) or 'Off on port 53. UniFi keeps answering.')
        if panel=='local':
            detail('Dashboard access','All eligible LANs allowed by UniFi')
            note('Includes guest and IoT if permitted, even when unchecked for DNS.',tone='gold')
        else:detail('Dashboard access',', '.join(n.removesuffix('/32') for n in panel.split(',')))
        if self.scopes:
            note('DNS requests from these devices to port 53 on the gateway will be filtered.',tone='muted')
        note('Save the admin password when setup finishes. It appears only once.',tone='gold')


@dataclass
class TailscaleStep:
    link_name: str = ''
    advanced: dict | None = None

    @classmethod
    def collect(cls,apps,facts,host,registry):
        initial=initial_node()
        if selector.reserved_rows and facts.gateway_python:
            proposal=sharing_options(facts,initial,installing=True)
            if proposal is None:return None
            if not proposal:return cls()
            return cls(proposal['hostname'],proposal)
        note('Press Enter and approve the link for '+initial['hostname']+' when setup finishes.',tone='muted')
        labels=['Leave unlinked','Link after setup · no shared networks']
        if facts.gateway_python:labels.append('Advanced options · name, networks and exit node')
        mode=choice('Connect your account?',labels,default=2)
        if mode==1:return cls()
        if mode==2:return cls(initial['hostname'])
        app_heading(apps,'tailscale',advanced=True,registry=registry)
        proposal=ts_proposal(facts,host,initial,True)
        if proposal is not None:return cls(proposal['hostname'],proposal)

    def show(self):
        if not self.link_name:
            note('Install without linking an account.')
            return
        detail('Link after setup',self.link_name)
        if self.advanced:
            detail('Incoming connections','yes' if self.advanced['incoming'] else 'no')
            detail('Networks',', '.join(self.advanced['subnets']) or 'none')
            detail('Exit node' if selector.reserved_rows else 'Internet access','yes' if self.advanced['exit_node'] else 'no')
            if self.advanced['subnets'] or self.advanced['exit_node']:
                note('Sharing enables incoming connections. Auto-approved routes can go live at sign-in.',tone='gold')
                if self.advanced['exit_node']:
                    note('Authorized devices can use your public IP for internet access.',tone='gold')
        else:
            note('No incoming connections, shared networks or exit node.',tone='muted')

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
            raise ValueError('This app requires Python 3.9 or later on the gateway.')
        answers=service.settings({})
        note(service.card.description,tone='muted')
        for advanced in (False,True):
            questions=[q for q in service.questions if q.advanced==advanced]
            if not questions:continue
            if advanced:
                if choice('Settings',['Use recommended settings','Advanced options'])==1:break
                app_heading(apps,service.card.key,advanced=True,registry=registry)
            for q in questions:
                ids,labels=zip(*q.choices)
                answers[q.key]=ids[choice(q.title,labels,ids.index(q.default)+1)-1]
        return cls(service,service.settings(answers))

    def show(self):
        for q in self.service.questions:
            detail(q.title,dict(q.choices)[self.answers[q.key]])
        note('Offline local service. Updated with the manager.',tone='muted')


# Network integrations have their own dialogs. Local services share the form above.
def movistar_inventory(ssh):
    if ssh is None:
        raise ValueError('Check the gateway connection before choosing a WAN.')
    source = (ucg.ROOT/'gateway/movistar.py').read_bytes()
    result = sp.check_output(ucg.transport(ssh, ['python3','-IB','-','inspect']), input=source, timeout=30)
    return json.loads(result)


@dataclass
class MovistarStep:
    answers: dict

    @classmethod
    def collect(cls, apps, facts, host, registry, *, ssh, sample, previous=None):
        from gateway import movistar as ms
        note('Spain · Experimental · Original project by Heriberto (@ghosthvj)', tone='muted')
        note('Keep Internet on VLAN 6. The selected services stay on until you clear or remove them.')
        if not facts.gateway_python:
            raise ValueError('Movistar requires Python 3.9 or later on the gateway.')
        state = sample if sample is not None else movistar_inventory(ssh)
        parents = state['parents']
        if not parents or not state['defaults']:
            note('No active Internet port with VLAN 6 detected. Check the WAN in UniFi.', tone='gold')
            return None
        lans = {dev:addr for dev,addr in state['lans'].items()
                if facts.addresses.get(addr)==[dev] and 'GUEST' not in (facts.zones.get(dev) or '')}
        if not lans:
            note('No eligible LAN bridges. Check network settings in UniFi.',tone='gold')
            return None
        previous = previous or {}
        initial = 3 if 'tv' in previous and 'voice' in previous else 2 if 'voice' in previous else 1
        mode = choice('Which services do you use?', ['TV only', 'Phone only', 'TV and phone', 'Back'],initial)
        if mode == 4:return None
        if len(parents)>1:
            initial = parents.index(previous['parent'])+1 if previous.get('parent') in parents else len(parents)+1
            port = choice('Which port carries Movistar Internet?', parents+['Back'],initial)
            if port>len(parents):return None
            parent = parents[port-1]
        else:
            parent = parents[0]
        values = {'parent':parent}
        labels = [str(ip.IPv4Interface(addr).network)+'  ·  '+name for name,addr in lans.items()]
        for key,title in [('tv','TV · VLAN 2'), ('voice','Phone · VLAN 3')]:
            if (mode == 1 and key == 'voice') or (mode == 2 and key == 'tv'):continue
            app_heading(apps, 'movistar', registry=registry)
            detail('Internet port',parent+' · VLAN 6 unchanged')
            heading(title)
            fields = {}
            saved = previous.get(key,{})
            if key == 'tv':
                note('Use the IPTV settings from your Movistar router. Never enter your Internet address.')
                address = ask_valid('IPTV address / prefix', saved.get('address',''), lambda s:str(ms.private_host(s)))
                fields['address'] = address
                fields['gateway'] = ask_valid('IPTV gateway', saved.get('gateway',''), lambda s:ms.pair(address,s)[1])
                note('Select only networks with a TV decoder.',tone='accent')
            else:
                note('Voice uses DHCP on VLAN 3. Keep your SIP login on the phone or adapter.')
                note('Select only networks with a phone or adapter.',tone='accent')
            initial = [i for i,(name,addr) in enumerate(lans.items()) if saved.get('lans',{}).get(name)==addr]
            if not saved and len(labels)==1:initial=[0]
            picks = selector.network_picker(labels, ink, initial=initial)
            if picks is None:return None
            fields['lans'] = dict(list(lans.items())[i] for i in picks)
            values[key] = fields
        try:
            settings = ms.validate(values)
            # A running configuration owns interfaces seen as conflicts. The
            # manager repeats the full check after stopping only this app.
            if not previous or facts.movistar_mode != 'active':
                ms.check(settings, state)
        except ValueError as exc:
            note(str(exc)+'. No changes made.',tone='gold')
            return None
        return cls(settings)

    def show(self):
        detail('Original project','Heriberto (@ghosthvj) · unifi_triple_vlan')
        detail('Internet',self.answers['parent']+' · VLAN 6 unchanged')
        for key,title in [('tv','TV · VLAN 2'), ('voice','Phone · VLAN 3')]:
            if key not in self.answers:continue
            data = self.answers[key]
            detail(title,', '.join(data['lans']))
            if key == 'tv':
                detail('IPTV',data['address']+' via '+data['gateway'])
                note('Decoder DNS · 172.26.23.3. Set on the decoder only if needed.',tone='muted')
            else:
                detail('Voice','DHCP · SIP 10.31.255.134 UDP 5070 · telefonica.net')
        note('Remove configuration to stop these services and erase their settings.',tone='muted')


def stopliga_key():
    import getpass
    import warnings
    from gateway.stopliga import key_value
    note('Create a local key in UniFi Network → Settings → Integrations.')
    note('Use a dedicated key with permission to manage policies. It stays on this gateway.',tone='muted')
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        try:
            return key_value(getpass.getpass('  Local API key (hidden) > ').strip())
        except getpass.GetPassWarning:
            raise ValueError('Use a private terminal with hidden input for the API key.') from None


def stopliga_call(ssh, action, request=None):
    """The source is bundled with the installer. Only stdin carries credentials."""
    if action in ('inspect','devices','preview'):
        source = (ucg.ROOT/'gateway/stopliga.py').read_text()
        cmd = ['python3','-IB','-c',source,action]
    else:
        cmd = [ucg.REMOTE, 'stopliga-'+action]
    result = sp.run(ucg.transport(ssh,cmd),input=json.dumps(request or {}).encode(),
                    capture_output=True,timeout=125)
    if result.returncode:
        reason = result.stderr.decode(errors='replace').strip()
        raise ValueError(reason if reason.startswith('StopLiga · ') and reason.isprintable()
                         and len(reason)<200 else 'Could not complete StopLiga setup. Check Network and the key.')
    if action in ('inspect','info','options','devices','preview'):
        return json.loads(result.stdout)
    return result.stdout.decode().strip()


@dataclass
class StopLigaStep:
    answers: dict
    vpn_name: str
    count: int
    key: str = field(default='',repr=False)

    def show(self):
        detail('VPN client',self.vpn_name)
        detail('Devices',', '.join(self.answers['clients']) or 'All clients')
        detail('ISP',self.answers['isp'] or 'All providers')
        detail('Check interval','5 minutes')
        detail('UniFi policy','StopLiga · '+('Reuse approved policy' if self.answers['existing'] else 'Create on first block'))
        if self.count:
            noun='IP' if self.count==1 else 'IPs'
            note(f'{self.count} affected {noun} now. Other destinations keep their usual route.')
        else:
            note('No matching IPs now. The policy stays off until a block is detected.')
        note('If the VPN is down, UniFi can use the normal connection.',tone='muted')

    @classmethod
    def collect(cls, apps, facts, host, registry, *, ssh, sample, previous=None):
        from gateway.stopliga import validate
        note('StopLiga by Jonatan Castro (@jcastro) · Independent gateway edition',tone='muted')
        note('Send only the affected IPs from Hayahora through a UniFi VPN client.')
        if not facts.gateway_python:
            raise ValueError('StopLiga requires Python 3.9 or later on the gateway.')
        old = previous or {}
        key = ''
        if sample is not None:
            data = sample['stopliga']
        elif previous:
            data = stopliga_call(ssh,'options')
        else:
            key = stopliga_key()
            note('Checking UniFi and your VPN clients…')
            data = stopliga_call(ssh,'inspect',{'key':key})
        existing = old.get('existing') if previous else data['existing']
        if existing and not previous:
            heading('Existing StopLiga policy')
            note('Stop the previous sync first. Never run two managers for this policy.',tone='gold')
            note('The store will manage this disabled policy and restore it when removed.')
            detail('Policy ID',existing['id'])
            if not actions('Reuse this policy',safe_default=True):
                return None
        vpns = {k:v['name'] for k,v in data['vpns'].items() if v['available']}
        if not vpns:
            raise ValueError('Connect a VPN client in UniFi Network and try again.')
        names=list(vpns)
        if len(vpns)==1:
            vpn=names[0]
            detail('VPN client',vpns[vpn])
        else:
            labels=[name if list(vpns.values()).count(name)==1 else name+' · '+k[-6:] for k,name in vpns.items()]
            selected=choice('Which VPN should StopLiga use?', labels+['Back'],
                            names.index(old['vpn'])+1 if old.get('vpn') in names else 1)
            if selected>len(names):return None
            vpn=names[selected-1]
        isp,clients=old.get('isp',''),old.get('clients',[])
        pick=choice('Who should use this policy?',[
            'Keep current devices and ISP' if previous else 'All clients · all providers',
            'Choose devices or ISP','Back'])
        if pick==3:return None
        preview=data if sample is not None else stopliga_call(ssh,'preview')
        counts=preview['providers']
        isp=next((k for k in counts if k.casefold()==isp.casefold()),isp)
        if pick==2:
            providers=['',*sorted(counts,key=str.casefold)]
            num=choice('Internet provider',['All providers',*providers[1:],'Back'],providers.index(isp)+1 if isp in providers else 1)
            if num>len(providers):return None
            isp=providers[num-1]
            mode=choice('Devices',['All clients','Select devices','Back'],2 if clients else 1)
            if mode==3:return None
            if mode==1:
                clients=[]
            else:
                devices=(data['devices'] if sample is not None else stopliga_call(ssh,'devices',
                         {'key':key,'site':data['site'],'pin':data['pin']}))
                for mac in clients:devices.setdefault(mac,'Previously selected')
                keys=sorted(devices,key=lambda m:(devices[m].casefold(),m))
                if not keys:
                    raise ValueError('No clients found. Connect a device and try again.')
                selected=selector.network_picker([devices[m]+' · '+m for m in keys],ink,
                       initial=[keys.index(m) for m in clients],noun='device',limit=64)
                if selected is None:return None
                clients=[keys[i] for i in selected]
        values=validate(dict(vpn=vpn,site=data['site'],pin=data['pin'],existing=existing,isp=isp,clients=clients))
        if isp and isp not in counts:
            raise ValueError('Selected provider unavailable. Choose a provider from the current list.')
        return cls(values,vpns[vpn],counts[isp] if isp else preview['count'],key)

    def apply(self,ssh,revision):
        request={'revision':revision,'new':self.answers,'key':self.key}
        try:
            note(stopliga_call(ssh,'edit',request))
        finally:
            self.key=''

    def finish(self,ssh):
        next_page()
        heading('StopLiga','INSTALLED')
        try:
            saved=stopliga_call(ssh,'info')
            if saved['settings']:
                raise ValueError('Settings already exist. Review StopLiga before making changes.')
            self.apply(ssh,saved['revision'])
        except (ValueError, OSError, sp.SubprocessError) as exc:
            note(str(exc) if isinstance(exc,ValueError) else 'Connection interrupted.',tone='gold')
            note('Open StopLiga to check or finish setup. Other apps were not changed.',tone='gold')


def stopliga_menu(act,ssh,facts,host):
    heading('StopLiga','UNIFI POLICY')
    if act=='stopliga-sync':
        if actions('Sync now'):
            note(stopliga_call(ssh,'sync'))
        return
    saved=stopliga_call(ssh,'info')
    old=saved['settings']
    if act=='stopliga-info':
        note(stopliga_call(ssh,'status'))
        if old:
            detail('VPN client ID',old['vpn'])
            detail('Devices',', '.join(old['clients']) or 'All clients')
            detail('ISP',old['isp'] or 'All providers')
            detail('Policy ID',saved['route'] or 'Waiting for first block')
            note('Open the policy table in UniFi Network and search for StopLiga.')
        return
    if act=='stopliga-clear':
        note('Restore the original policy if imported, or delete the one created by this app.')
        note('Remove the saved key and settings. The app stays installed.',tone='gold')
        if actions('Remove configuration',safe_default=True):
            stopliga_call(ssh,'clear',{'revision':saved['revision']})
            note('Configuration removed.',tone='green')
        return
    if act=='stopliga-key':
        if not old:
            note('Settings changed. Reopen StopLiga to configure it.',tone='gold')
            return
        key=stopliga_key()
        data=stopliga_call(ssh,'inspect',{'key':key,'reconnect':True})
        if data['site']!=old['site']:
            raise ValueError('Different site. Current settings kept.')
        if old['pin']!=data['pin']:
            note('The local certificate changed. Check its fingerprint before reconnecting.',tone='gold')
            detail('SHA-256',data['pin'])
        if actions('Reconnect',safe_default=True):
            note(stopliga_call(ssh,'edit',{'revision':saved['revision'],'key':key,'reconnect':True,'new':dict(old,pin=data['pin'])}))
        return
    plan=StopLigaStep.collect('stopliga',facts,host,REGISTRY,ssh=ssh,sample=None,previous=old)
    if not plan or plan.answers==old:
        note('No changes made.')
        return
    next_page()
    heading('Review StopLiga changes','APPLY')
    plan.show()
    if actions('Apply'):
        plan.apply(ssh,saved['revision'])



STEPS={'adguard':AdGuardStep,'tailscale':TailscaleStep,'movistar':MovistarStep,'stopliga':StopLigaStep}


@dataclass
class Setup:
    """One result per selected application. Setup can read controller settings but cannot apply changes before confirmation."""
    apps: str
    registry: Registry
    steps: dict = field(default_factory=dict)

    @property
    def local_options(self):
        settings={k:step.answers for k,step in self.steps.items() if k in self.registry.local or k in NETWORK_APPS}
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

    def summary(self, *, updates=True, preview=False, ssh=None):
        next_page()
        heading('Review your selection', 'PREVIEW' if preview else 'BEFORE INSTALLATION')
        for key,step in self.steps.items():
            note(self.registry.labels[key],tone='title')
            step.show()
            if key=='adguard' and not preview:show_dhcp(ssh,step.scopes,review=True)
        print()
        note('WAN, gateway DNS and DHCP stay unchanged.')
        if 'tailscale' in self.steps and not preview:
            note('Install downloads, verifies and installs Tailscale.'+
                 (' Then open the private sign-in link.' if self.link_name else ''))
        if 'movistar' in self.steps:
            note('Install applies the selected VLANs, routes and firewall rules, including after a reboot.',tone='gold')
            note('Manager updates pause while Movistar is installed. Other apps keep their update schedule.',tone='muted')
        if 'stopliga' in self.steps:
            note('Install starts policy sync. Manager updates use the manual installer while StopLiga is installed.',tone='gold')
        if updates and vendor_updates(self.apps,self.registry):
            local=(self.registry.local.keys() | NETWORK_APPS) & set(self.registry.members(self.apps))
            target='apps' if local else 'apps and manager'
            note('Automatic updates · On for '+target+' · Stable releases every 24 hours',tone='muted')
        if preview:note('Preview only. Nothing will be downloaded or installed.',tone='gold')
        return actions('Install')

    def link(self, run, facts):
        if not self.link_name:return
        app_heading(self.apps,'tailscale',registry=self.registry)
        self.steps['tailscale'].link(run,facts)


def configure(apps,facts,host,*,registry=REGISTRY,first_heading=False,ssh=None,sample=None):
    """The router, the SSH client and the local preview share the same sequence."""
    plan=Setup(apps,registry)
    for position,key in enumerate(registry.members(apps)):
        if position or not first_heading:app_heading(apps,key,registry=registry)
        if key in registry.local:
            step=LocalStep.collect(registry.local[key],apps,facts,registry)
        elif key in NETWORK_APPS:
            step=STEPS[key].collect(apps,facts,host,registry,ssh=ssh,sample=sample)
        else:
            step=STEPS[key].collect(apps,facts,host,registry)
        if step is None:
            note('Installation canceled. No changes were made.')
            return None
        plan.steps[key]=step
    return plan


def preview_setup(three=False):
    brand('PREVIEW',preview=True)
    registry=Registry((SAMPLE_SERVICE,),builtins=BUILTINS[:2]) if three else REGISTRY
    apps=catalog(registry)
    if apps is None:
        note('Preview complete. No changes were made.')
        return
    demo=ucg.Facts('arm64',{'10.73.0.1/24':['br0'],'10.73.10.1/24':['br10']},set(),False,
                   apps=apps,peer='10.73.0.2',
                   zones={'br0':'UBIOS_LAN_LOCAL_USER','br10':'UBIOS_CUSTOM1_LOCAL_USER'},
                   neighbours=('br0 10.73.0.2','br0 10.73.0.3','br10 10.73.10.7'))
    note('Sample networks and devices. Press Enter to accept the option in brackets.',tone='muted')
    sample=dict(parents=['eth4'],defaults=['ppp0'],lans={names[0]:addr for addr,names in demo.addresses.items()},
                vlans=[['eth4',6]], links=['br0','br10','eth4'], addresses={'br0':['10.73.0.1/24'],'br10':['10.73.10.1/24']},
                tools=['improxy','iptables','iptables-save','udhcpc'], sip=True, proxy_busy=False, forwarding=True,
                tables=[],priorities=[],conflicts=[],routes=['10.73.0.0/24','10.73.10.0/24'])
    sample['stopliga']={'pin':'a'*64, 'site':'default', 'existing':None, 'count':0,
        'providers':{'DIGI':0,'Masmovil':0,'Movistar':0,'Orange':0,'Vodafone':0},
        'vpns':{'vpn1':{'name':'Home VPN','available':True}},
        'devices':{'02:00:00:00:00:01':'Laptop','02:00:00:00:00:02':'TV'}}
    plan=configure(apps,demo,'10.73.0.1',registry=registry,sample=sample)
    if plan and plan.summary(preview=True):
        note('The gateway would apply these settings now.' if apps in NETWORK_APPS else 'On the gateway, downloads and checks would start now.')
        if plan.link_name:note('Tailscale would ask you to approve a private link.')
    note('Preview complete. No changes were made.')


def tailscale(run,facts,host,existing=False):
    initial=initial_node()
    if existing and not facts.ts_options:
        print('Update the gateway installer and check Python 3 before configuring Tailscale.')
        return
    info=run('ts-info') if existing else initial
    if existing and (not selector.reserved_rows or info['state']=='Stopped'):ts_summary(info)
    if info['state']=='NeedsLogin':
        if selector.reserved_rows and facts.gateway_python:
            return ts_advanced(run,facts,host,initial,True)
        choices=['Leave unlinked','Link now without advertising routes or allowing incoming connections']
        if facts.gateway_python:choices.append('Link and choose advanced options')
        else:print('Advanced options require Python 3.9 or later on the gateway.')
        mode=choice('Tailscale',choices)
        if mode==2:ts_login(run,node_name('unifi-gateway'))
        elif mode==3:ts_advanced(run,facts,host,initial,True)
        return
    if info['state']=='Stopped':
        if info['protected'] and yn('Resume Tailscale with these settings?'):
            if info['exit_node'] or info['subnets']:
                if not actions('Advertise',safe_default=True):return
            run('ts-resume')
        return
    if info['state']!='Running':
        if selector.reserved_rows:return approval_check(run,info)
        print('Wait for the node to connect and check https://login.tailscale.com/admin/machines.')
        return
    if selector.reserved_rows:
        next_page()
        heading('Tailscale · '+info['hostname'])
    mode=choice('Node settings',['Keep current settings','Change name, incoming connections, subnets or exit node',
                                        'Withdraw all routes and block incoming connections','Pause without unlinking this node','Check account and route approvals'])
    if mode==5:return approval_check(run,info)
    if mode==4:
        if actions('Pause',safe_default=True):run('ts-pause')
    elif mode==3:
        if actions('Remove',safe_default=True):run('routes')
    elif mode==2:
        if not info['protected']:raise ValueError('External node preferences require manual review.')
        ts_advanced(run,facts,host,info,False)


def available_apps(facts, registry=None):
    """Offer one compatible addition, independent of the installed profile."""
    registry = registry or REGISTRY
    if facts.saved_only or facts.custom or not facts.gateway_python or not facts.can_add:
        return []
    installed = registry.members(facts.apps)
    choices = []
    for key in registry.keys:
        if key in installed:
            continue
        try:
            registry.encode((*installed,key))
            registry.encode((key,))
        except ValueError:
            continue
        choices.append(key)
    return choices


def choose_addition(facts):
    apps = available_apps(facts)
    if not apps:
        raise ValueError('No additional apps are available.')
    if len(apps) == 1:
        return apps[0]
    index = choice('Install one more app',[REGISTRY.labels[k] for k in apps]+['Back'])
    return apps[index-1] if index <= len(apps) else None


def adguard_actions(facts,can_activate):
    items=[]
    if facts.panel_access:
        items.extend([('Dashboard URL and sign-in','dashboard',''),
                      ('Change dashboard access','panel-access','')])
    if not facts.custom:
        if getattr(facts,'edit_dns',False):
            items.append(('Change DNS networks','edit-dns',''))
        elif can_activate:
            items.append(('Enable DNS for configured networks','activate',''))
        if getattr(facts,'dns_rules',True) and (not can_activate or getattr(facts,'edit_dns',False)):
            items.append(('Remove DNS rules from port 53','dns-off','REMOVE'))
    return items


def tailscale_actions(facts,can_activate):
    items=[]
    if facts.ts_options:items.append(('View status and advertised routes','ts-info',''))
    items.append(('Configure account, subnets and exit node','ts',''))
    return items


# Like STEPS, only dedicated network integrations need custom actions.
# Local services get their own settings page directly from the registry.
def movistar_actions(facts,can_activate):
    mode=facts.movistar_mode
    if mode=='legacy':
        return [('How to upgrade from the preview','movistar-upgrade','')]
    if mode=='empty':
        return [('Configure TV or phone','movistar-edit','')]
    if mode=='invalid':
        return [('Remove configuration','movistar-clear','')]
    return [('View configuration','movistar-info',''),
            ('Change services or LANs' if mode=='active' else 'Review and apply saved settings','movistar-edit',''),
            ('Check network setup' if mode=='active' else 'Check compatibility','movistar-check',''),
            ('Remove configuration','movistar-clear','')]


def stopliga_actions(facts,can_activate):
    if facts.stopliga_mode=='empty':
        return [('Configure StopLiga','stopliga-edit','')]
    return [('View policy and status','stopliga-info',''),
            ('Sync now','stopliga-sync',''),
            ('Change VPN, devices or ISP','stopliga-edit',''),
            ('Reconnect API key','stopliga-key',''),
            ('Remove configuration','stopliga-clear','')]


APP_ACTIONS={'adguard':adguard_actions,'tailscale':tailscale_actions,'movistar':movistar_actions,
             'stopliga':stopliga_actions}


def app_actions(key,facts,can_activate):
    installed=REGISTRY.members(facts.apps)
    if key not in installed:
        raise ValueError('App is no longer installed.')
    if facts.saved_only:
        items=[('Restore saved apps and settings','repair','REPAIR')]
        if not facts.custom:items.append(('Delete all saved apps and data','purge','DELETE'))
        return items
    if key in REGISTRY.local:
        items=[('View settings','local-info',key)]
    else:
        items=APP_ACTIONS[key](facts,can_activate)
    if not items:
        items.append(('Status and diagnostics','status',''))
    if not facts.custom:
        if facts.app_update and key in ('adguard','tailscale') and not facts.legacy_filter:
            items.append(('Check for updates','app-update',key))
        if len(installed)==1:
            items.append(('Delete '+REGISTRY.labels[key]+' and the manager','purge','DELETE'))
        elif getattr(facts,'remove_one',False):
            items.append(('Delete '+REGISTRY.labels[key]+' and its data','remove-app',key))
    return items


def store_actions(facts,offline):
    if facts.saved_only:return {':exit':('Exit',None)}
    updates=[]
    advanced=[('Repair after a reboot or update','repair','REPAIR')]
    if not facts.custom:
        if facts.updates and vendor_updates(facts.apps):
            updates.append(('Update apps and choose frequency · '+('automatic' if facts.app_auto else 'manual'),'apps',''))
        if facts.manager_updates and not (REGISTRY.local.keys() | NETWORK_APPS) & set(REGISTRY.members(facts.apps)):
            updates.append(('Manager updates · '+('automatic' if facts.manager_auto else 'manual'),'manager',''))
        if not offline:
            updates.append(('Update and keep selected apps and data','update','UPDATE'))
        advanced.extend([('Roll back to the previous version','rollback','ROLLBACK'),
                         ('Uninstall and keep data','uninstall','UNINSTALL'),
                         ('Delete all installed apps and their data','purge','DELETE')])
    tools={}
    if updates:tools[':updates']=('Updates',updates)
    tools[':status']=('Status and diagnostics',None)
    tools[':advanced']=('Advanced',advanced)
    tools[':exit']=('Exit',None)
    return tools


def maintenance_choice(facts,offline,can_activate):
    """Choose one app or one shared store action. Rendering is read-only."""
    installed=REGISTRY.members(facts.apps)
    available=available_apps(facts)
    present='Saved data' if facts.saved_only else 'Installed'
    states={key:(present if key in installed else 'Available' if key in available else 'Unavailable')
            for key in REGISTRY.keys}
    tools=store_actions(facts,offline)
    focus=None
    while True:
        next_page()
        focus=selector.catalog(ink,REGISTRY.cards,registry=REGISTRY,single=True,states=states,
                               tools={key:title for key,(title,_) in tools.items()},initial=focus)
        if focus is None:return ('Exit','exit','')
        if focus in available:
            return ('Install '+REGISTRY.labels[focus],'add',focus)
        if focus in tools:
            title,items=tools[focus]
            if items is None:return (title,focus[1:],'')
        else:
            title=REGISTRY.labels[focus]
            items=app_actions(focus,facts,can_activate)
        next_page()
        if facts.saved_only:
            heading('Saved data','SERVICES REMOVED')
            note('Restore or delete the entire saved installation. This affects all listed apps.',tone='gold')
            title=REGISTRY.label(facts.apps)
        if focus==':updates' and offline and not facts.manager_updates:
            note('Use the new installer to update the manager.',tone='muted')
        if focus=='stopliga':
            detail('Original project','Jonatan Castro (@jcastro)')
            note('Not configured' if facts.stopliga_mode=='empty' else 'UniFi policy · Checked every 5 minutes')
        if focus=='movistar':
            detail('Original project','Heriberto (@ghosthvj)')
            note({'empty':'Not configured','saved':'Saved settings are inactive until you apply them.',
                  'invalid':'Settings could not be read. Remove configuration to start over.',
                  'legacy':'The previous manager must be updated before applying settings.'}.get(
                      facts.movistar_mode,'Configured · starts automatically after a reboot.'))
        sections={}
        groups={'stopliga-clear':'Removal','movistar-clear':'Removal','dashboard':'Dashboard','panel-access':'Dashboard','edit-dns':'DNS filtering',
                'activate':'DNS filtering','dns-off':'DNS filtering','ts-info':'Connection',
                'ts':'Connection','app-update':'Updates','remove-app':'Removal',
                'purge':'Removal','uninstall':'Removal'}
        for i,(_,action,_) in enumerate(items,1):
            group=groups.get(action)
            if group and group not in sections.values():sections[i]=group
        labels=[item[0] for item in items]+['Back']
        if sections:sections[len(labels)]=''
        index=choice(title,labels,sections=sections)
        if index<=len(items):return items[index-1]


def addition_key(result,facts):
    """Revalidate the selected ID after crossing the offline installer boundary."""
    if not isinstance(result,str) or not result.startswith('add:'):
        return None
    key=result[4:]
    if key not in available_apps(facts):
        raise ValueError('This app is no longer available. Open the catalog again.')
    return key


def local_dns_action(act,run,facts,dns_setup):
    if getattr(facts,'legacy_dns_pair',False):
        note('Update the installed manager before changing local DNS.',tone='gold')
        note('Choose Updates → Update and keep selected apps and data. Then reopen AdGuard Home.')
        return
    try:
        if act in ('activate','edit-dns'):
            return dns_setup()
        heading('Restore UniFi DNS for local devices?')
        note('Check that UniFi can resolve DNS before continuing.',tone='gold')
        if not actions('Remove',safe_default=True):return
        run('dns-off')
        ensure_link(facts,run('doctor'))
        note('Local devices using the gateway now use UniFi DNS.',tone='green')
        note('AdGuard Home and the dashboard remain available.')
    except sp.CalledProcessError as exc:
        if exc.returncode==255:raise
        note('Could not verify local DNS. Open Status and diagnostics.',tone='error')
    except (ValueError,RuntimeError,OSError) as exc:
        note(str(exc),tone='error')


def maintenance(ssh,run,facts,host,offline=False,dns_setup=None):
    label,act,word=maintenance_choice(facts,offline,bool(dns_setup))
    if act=='exit':return 'exit'
    if act=='add':return 'add:'+word
    next_page()
    if act.startswith('stopliga-'):
        return stopliga_menu(act,ssh,facts,host)
    if act=='movistar-upgrade':
        note('Use the latest installer. Choose Updates → Update and keep selected apps and data.')
        note('Your saved plan stays off until you apply it in the Movistar menu.')
        return
    if act in ('movistar-info','movistar-check','movistar-clear','movistar-edit'):
        from gateway.movistar import validate
        heading('Movistar Triple VLAN','EXPERIMENTAL')
        def cmd(action):
            return ucg.transport(ssh,[ucg.REMOTE, action])
        if act=='movistar-check':
            if sp.run(cmd(act),timeout=60).returncode:
                note('Check the last Movistar message before retrying.',tone='gold')
            return
        saved=json.loads(sp.check_output(cmd('movistar-info'),timeout=30))
        if act=='movistar-clear':
            heading('Remove Movistar configuration?')
            note('Stop TV and phone. Remove their VLANs, routes, firewall rules and saved settings.')
            note('Movistar stays installed. Internet and other apps keep their settings.',tone='gold')
            if actions('Remove configuration',safe_default=True):
                request=json.dumps({'revision':saved['revision']}).encode()
                if sp.run(cmd(act),input=request,timeout=240).returncode:
                    note('Removal incomplete. Check Movistar status before retrying.',tone='error')
                else:note('Configuration removed. You can set up Movistar again.',tone='green')
            return
        old=validate(saved['settings']) if saved['settings'] else None
        if act=='movistar-info':
            if old:MovistarStep(old).show()
            else:note('No saved configuration.')
            return
        plan=MovistarStep.collect('movistar',facts,host,REGISTRY,ssh=ssh,sample=None,previous=old)
        if plan is None or (saved['mode']=='active' and old==plan.answers):
            note('No changes made.')
            return
        next_page()
        heading('Review Movistar changes','APPLY')
        plan.show()
        note('Apply now and start automatically after reboot. Existing TV or phone sessions may disconnect.',tone='gold')
        if actions('Apply'):
            request=json.dumps({'revision':saved['revision'],'new':plan.answers}).encode()
            if sp.run(cmd(act),input=request,timeout=560).returncode:
                note('Could not apply settings. Check the last message and Movistar status.',tone='error')
            else:note('Movistar settings applied.',tone='green')
        return
    if act=='dashboard':
        if ssh==[]:return run('panel-info')
        def read(name):
            return sp.check_output(ucg.transport(ssh,['cat','/data/ucg-fiber/'+name]),text=True,timeout=10)
        address,policy=read('panel.conf').split()
        port=ucg.port(read('ports.conf').split()[2])
        heading('AdGuard Home','DASHBOARD')
        detail('Dashboard',f'https://{ucg.lan(address).ip}:{port}/','accent')
        detail('Access',panel_access.describe(policy))
        note('Sign in with your saved credentials.')
        return
    if act=='ts-info':
        ts_summary(run('ts-info'))
        note(MACHINES,tone='accent')
        return
    if act=='local-info':
        service=REGISTRY.local[word]
        data=sp.check_output(ucg.transport(ssh,['cat','/data/ucg-fiber/apps/'+word+'.json']),timeout=10)
        heading(service.card.name,'SETTINGS')
        LocalStep(service,service.settings(json.loads(data))).show()
        return
    if act=='panel-access':return change_panel(ssh,facts)
    if act in ('activate','edit-dns','dns-off'):
        return local_dns_action(act,run,facts,dns_setup)
    if act=='manager':
        note('Manager updates keep your apps, accounts and settings. Services may restart briefly.')
        selected=choice('Manager updates',[
            'Check for stable updates',
            'Install the latest stable version now',
            'Switch to manual updates' if facts.manager_auto else 'Automatically install stable updates every 24 hours',
            'Advanced · install a newer pre-release',
            'Back without changes'])
        if selected==5:return
        action=('manager-check','manager-apply','manager-off' if facts.manager_auto else 'manager-on','manager-preview')[selected-1]
        if selected==4:note('Pre-releases are for testing. Back up your settings first.',tone='gold')
        button={2:'Update',3:'Disable' if facts.manager_auto else 'Enable',4:'Update'}.get(selected)
        if button and not actions(button,safe_default=selected in (3,4)):return
        release=ucg.execute(ssh,action)
        if selected==1 and release:
            note('Update the manager to '+release+'?')
            if actions('Update'):ucg.execute(ssh,'manager-apply',(release,))
        return
    if act=='app-update':
        if word not in ('adguard','tailscale') or word not in REGISTRY.members(facts.apps):
            raise ValueError('Reopen the catalog and select an installed app.')
        heading(REGISTRY.labels[word],'UPDATES')
        if ucg.execute(ssh,'updates-check',(word,)):
            note('Only '+REGISTRY.labels[word]+' will restart.',tone='gold')
            if actions('Update'):
                ucg.execute(ssh,'updates-apply',(word,))
                ensure_link(facts,run('doctor'))
        return
    if act=='apps':
        selected=choice('Installed app updates',
            ['Check for updates without installing','Install stable updates now','Automatic every 24 hours','Manual only','Back without saving'])
        if selected==5:return
        if selected==2:
            note('Services may pause briefly.',tone='gold')
            if not actions('Update'):return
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
        note('Services may restart. Use a local console and wait for the operation to finish.',tone='gold')
    if act=='remove-app':
        key=word
        if key not in REGISTRY.members(facts.apps) or len(REGISTRY.members(facts.apps))<2:
            raise ValueError('App selection changed. Open the catalog again.')
        note('Deletes its active data and disables rollback. Separate backups are kept.',tone='gold')
        if key=='stopliga':
            note('The store will restore an imported policy or delete its own StopLiga policy.')
        if key in ('adguard','tailscale') and facts.legacy_filter:
            note('Shared Tailscale DNS will stop. Check native DNS and remote access first.',tone='gold')
        heading('Remove '+REGISTRY.labels[key]+'?')
        if actions('Delete',safe_default=True):
            ucg.execute(ssh,'remove-app',(key,facts.apps))
            return 'removed'
        return
    if act=='purge':
        note('This permanently deletes the manager, all listed apps, settings and local keys.',tone='gold')
        if REGISTRY.has(facts.apps,'stopliga'):
            note('The store will restore an imported policy or delete its own StopLiga policy.',tone='gold')
        else:
            note('Back up your data and check native DNS first. UniFi settings stay in place.',tone='gold')
        heading('Remove '+REGISTRY.label(facts.apps)+'?')
        if actions('Delete',safe_default=True):
            run('purge','--confirm','DELETE')
            return 'purged'
        return
    if act=='rollback':
        note('Rolling back also restores AdGuard settings from the previous backup.',tone='gold')
    if act=='uninstall':
        note('All managed services will stop. Their settings and keys stay on the gateway.',tone='gold')
    if act in ('uninstall','rollback') and REGISTRY.has(facts.apps,'adguard'):
        note('Check that UniFi can resolve DNS before continuing.',tone='gold')
    if act=='update' and facts.legacy_filter:
        # Only an explicit upgrade can retire an old opt-in redirect.
        heading('Remove the old gateway DNS redirect and update?')
        note('Remote clients using this gateway may switch to unfiltered UniFi DNS.',tone='gold')
        note('Your Tailscale account DNS settings and local AdGuard networks stay unchanged.')
        note('Removal is permanent even if the later update fails.')
        if not actions('Remove and update',safe_default=True):return
    elif word:
        heading(label+'?')
        if not actions('Roll back' if act=='rollback' else word.title(),safe_default=act!='update'):return
    if act=='update' and facts.legacy_filter:
        try:
            run('update','--retire-legacy-filter')
        except (ValueError,RuntimeError,sp.CalledProcessError) as exc:
            if isinstance(exc,sp.CalledProcessError) and exc.returncode==255:raise
            note('Update incomplete. Check the last message and open Status and diagnostics.',tone='error')
            return
    else:
        run(act)
    if act not in ('status','uninstall'):
        run('status')
        ensure_link(facts,run('doctor'))

@ucg.interactive(brief=True)
def wizard(host,port,apps,ssh):
    def run(*args):
        if args==('status',):return wizard_status(ssh)
        return ucg.main(['--host',host,'--ssh-port',port,'--apps',apps or 'adguard',*args],connection=ssh)
    facts=run('doctor')
    show_platform(facts)
    adding=facts.existing
    if adding:
        apps=facts.apps
        result=maintenance(ssh,run,facts,host)
        if result in ('purged','removed'):return result
        apps=addition_key(result,facts)
        if not apps:return 'exit' if result=='exit' else 'again'
        note('Existing apps keep their settings and update schedule.')
    elif apps is None:
        apps=catalog()
        if apps is None:return
        facts=run('doctor')
        if facts.existing:raise ValueError('Installation changed. Reopen the menu.')
    plan=configure(apps,facts,host,ssh=ssh)
    if plan is None:return 'again'
    opts,scopes=plan.options,plan.scopes
    run('plan',*opts)
    if not plan.summary(updates=facts.gateway_python and not adding,ssh=ssh):
        print('Canceled before installation.')
        return 'again'
    stage(1,'Check '+REGISTRY.labels[apps]+' compatibility' if apps in NETWORK_APPS else 'Download, verify and test in isolation')
    if apps not in NETWORK_APPS:
        run('trial',*plan.local_options,*(['--repeat'] if adding else []))
    stage(2,'Install and verify services')
    password=secrets.token_urlsafe(21) if REGISTRY.has(apps,'adguard') else None
    try:
        ucg.generated_password=password
        run('add' if adding else 'install',*opts)
    finally:
        ucg.generated_password=None
    if password:
        heading('New AdGuard Home account · admin')
        detail('Password',password)
        note('Save this password now. It appears only once.',tone='gold')
    if not adding:wizard_status(ssh,preparing=True)
    ensure_link(facts,run('doctor'))
    stage(3,'Network settings')
    if REGISTRY.has(apps,'adguard'):
        heading('AdGuard Home','DASHBOARD CHECK')
        verify_https(ssh,host)
        if scopes:enable_dns(ssh,host,scopes,facts,lambda:run('doctor'))
    if REGISTRY.has(apps,'tailscale'):
        plan.link(run,facts)
        ensure_link(facts,run('doctor'))
    if 'movistar' in plan.steps:plan.steps['movistar'].show()
    if 'stopliga' in plan.steps:plan.steps['stopliga'].finish(ssh)
    note('Installation verified.',tone='green')
    return 'again'

def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args:
        if args in (['--demo-wizard'],['--demo-wizard','3']):
            return preview_setup(len(args)>1)
        if args in (['--demo-menu'],['--demo-menu','adguard'],['--demo-menu','tailscale'],['--demo-menu','movistar'],['--demo-menu','stopliga']):
            brand('PREVIEW',preview=True)
            profile=args[1] if len(args)>1 else 'both'
            demo=ucg.Facts('arm64',{},set(),True,apps=profile,updates=True,ts_options=True,panel_access=True,can_add=True)
            demo.manager_updates=True
            demo.manager_auto=demo.app_auto=True
            demo.remove_one=True
            demo.edit_dns=REGISTRY.has(profile,'adguard')
            label,_,_=maintenance_choice(demo,offline=True,can_activate=False)
            detail('Option',label)
            note('Preview complete. No changes were made.')
            return
        if args == ['--demo-panel']:
            brand('PREVIEW',preview=True)
            note('Sample networks and devices. Try ? followed by 1,E3.')
            demo = ucg.Facts('arm64', {'10.73.0.1/24':['br0'], '10.73.10.1/24':['br10']}, set(), True,
                zones={'br0':'UBIOS_LAN_LOCAL_USER', 'br10':'UBIOS_CUSTOM1_LOCAL_USER'},
                neighbours=('br0 10.73.0.2','br0 10.73.0.3','br10 10.73.10.7'))
            panel_prompt(demo,ucg.lan('10.73.0.1/24'),current='10.73.0.2/32')
            note('Preview complete. No changes were made.')
            return
        if args in (['--demo'],['--demo','20']):
            return preview_catalog(len(args)>1)
        if args in (['--help'],['-h']):
            print('Usage · setup.sh [--demo [20] | --demo-wizard [3] | --demo-panel | --demo-menu [adguard|tailscale|movistar|stopliga]]')
            print('Use --demo-wizard to try the full setup without installing anything.')
            print('Use --demo-menu to choose a maintenance action without running it.')
            print('Use --demo-panel to try dashboard access settings with sample devices and networks.')
            print('Run without options to start setup. --demo previews the selector without contacting the router.')
            print('Use --demo 20 to try a catalog of 20 apps.')
            return
        raise ValueError('Unknown option. Use --demo or --demo 20 to try the selector without installing.')
    os.umask(0o077)
    brand('FROM YOUR COMPUTER')
    print('Back up UniFi and keep local access and an alternative DNS resolver. Console SSH is required.')
    for tool in ('ssh','curl'):
        if not shutil.which(tool): raise ValueError('Missing '+tool)
    host,port=endpoint(ask('Gateway IP (optional SSH port, e.g. 192.168.1.1:2222)',suggest()))
    note('Select an installed app to manage its settings.')
    with session(host,port) as ssh:
        while True:
            result=wizard(host,port,None,ssh)
            if not return_to_catalog(result):return
            next_page()
            if result=='purged':note('All apps and the manager were removed.',tone='green')

if __name__=='__main__':
    try:
        with screen():main()
    except (KeyboardInterrupt,EOFError):
        sys.exit('\nOperation interrupted. If you already confirmed, run the wizard again to check status.')
    except sp.CalledProcessError as e:
        if e.returncode==255:sys.exit('SSH connection failed. Check the IP, port, host fingerprint and console access.')
        sys.exit('Setup stopped. Check the last message. If installation started, reopen the wizard and choose Status or Repair.')
    except (OSError,ValueError,RuntimeError,sp.SubprocessError,ucg.tarfile.TarError,http.client.HTTPException) as e:
        sys.exit(ink(f'Setup stopped · {e}','error',stream=sys.stderr))
