#!/usr/bin/env python3
"""DNS IPv4 solicitado al gateway. Mantiene primero las reglas de UniFi."""
from __future__ import annotations
import hashlib
import ipaddress as ip
import json
import os
from pathlib import Path
import re
import shlex
import socket
import subprocess as sp
import sys
import time

D = Path('/data/ucg-fiber')
FILE = D/'lan.json'
HOOK = 'UBIOS_INPUT_USER_HOOK'
OLD_TAG = 'ucgf-dns-lan-v2'
PRIVATE = tuple(map(ip.ip_network, ['10.0.0.0/8','172.16.0.0/12','192.168.0.0/16']))
ZONES = r'UBIOS_(?:LAN|GUEST|CUSTOM[0-9]+)_LOCAL_USER'
PROTOS = ('udp','tcp')

def require(ok, message):
    if not ok:
        raise ValueError(message)

def command(*args, absent=False):
    p=sp.run(args,text=True,capture_output=True,timeout=8)
    if absent and p.returncode==1:
        return None
    if p.returncode:
        raise RuntimeError(f'{args[0]} · no se pudo comprobar o aplicar la regla ({p.returncode})')
    return p.stdout

def ipt(table,*args,absent=False):
    return command('iptables','-w','3','-t',table,*args,absent=absent)

def rules(table,chain):
    results=[]
    for line in ipt(table,'-S',chain).splitlines():
        r=shlex.split(line)
        if r[:2]!=['-A',chain]:
            continue
        r=r[2:]
        if '--comment' in r:
            j=r.index('--comment')
            if j>=2 and r[j-2:j]==['-m','comment']:
                r=r[:j-2]+r[j+2:]
        results.append(r)
    return results

def zone(dev):
    choices=[r[3] for r in rules('filter',HOOK) if len(r)==4 and r[:3]==['-i',dev,'-j']]
    require(len(choices)==1 and re.fullmatch(ZONES,choices[0]),f'Zona UniFi no reconocida o interfaz externa · {dev}')
    return choices[0]

def privilege(chain,proto):
    # Only a plain permit for DNS qualifies. Never jump ahead of a block.
    for i,r in enumerate(rules('filter',chain),1):
        if (len(r)>2 and r[-2]=='-j' and r[-1].startswith('UCGF_ACL_')
                and '-p' in r and r[r.index('-p')+1]==proto):
            raise ValueError(f'La regla gestionada precede al permiso DNS de UniFi · {chain}')
        if r==['-j','ACCEPT']:
            return 0
        if r==['-p',proto,'-m',proto,'--dport','53','-j','ACCEPT']:
            return i+1
        if 'DROP' in r or 'REJECT' in r:
            blocked=(len(r)==7 and r[:3]==['-m','set','--match-set'] and
                     r[3].startswith('UBIOS_blocked_clients_') and r[4:]==['src','-j','DROP'])
            if not blocked:
                raise ValueError(f'Política de bloqueo personalizada o sin permiso DNS · {chain}')
    raise ValueError(f'Falta permiso DNS directo · {chain}')

def parse_row(row):
    fields={'dev','addr','src','zone'}
    require(isinstance(row,dict) and set(row) in (fields,fields|{'target'}) and
            all(isinstance(v,str) for v in row.values()),'Registro de LAN no válido')
    require(re.fullmatch(r'[A-Za-z0-9_.-]{1,15}',row['dev']) and re.fullmatch(ZONES,row['zone']),'Interfaz o zona no válida')
    a=ip.IPv4Interface(row['addr'])
    n=ip.IPv4Network(row['src'])
    if 'target' in row:
        require(any(ip.IPv4Address(row['target']) in p for p in PRIVATE),'Destino DNS no local')
    require(any(a.network.subnet_of(x) for x in PRIVATE) and a.network.prefixlen<=30 and
            a.ip not in (a.network.broadcast_address,a.network.network_address),'Gateway no válido')
    require(n.subnet_of(a.network) and n.prefixlen>=16 and
            not (n.prefixlen==32 and n.network_address in (a.ip,a.network.broadcast_address,a.network.network_address)),
            'El origen no pertenece a la LAN o es demasiado amplio')
    return a,n

def available():
    return [l.split() for l in command(str(D/'current/manage'),'lan-records').splitlines() if l.strip()]

def validate(rows):
    require(isinstance(rows,list) and 1<=len(rows)<=16,'Selecciona entre una y dieciséis redes')
    devs=set()
    networks=[]
    for r in rows:
        a,_=parse_row(r)
        require(r['dev'] not in devs and not any(a.network.overlaps(n) for n in networks),
                'Se han seleccionado redes solapadas o varios alias de la misma interfaz')
        networks.append(a.network)
        devs.add(r['dev'])
    if any('target' in r for r in rows):
        primary=str(ip.IPv4Interface(rows[0]['addr']).ip)
        require(all(r.get('target')==primary for r in rows),
                'El destino compartido debe coincidir con la primera LAN seleccionada')

def plan(args):
    addresses=(D/'address').read_text().split()
    require(len(addresses)==1,'Falta una IP de gestión inequívoca')
    shared=bool(args and args[0]=='--shared-listener')
    if shared:args=args[1:]
    if (D/'extra-lans').exists():
        addresses.extend((D/'extra-lans').read_text().split())
    allowed=[]
    if (D/'allowed-dns').exists():
        allowed=[ip.IPv4Network(v) for v in (D/'allowed-dns').read_text().split()]
    present=available()
    rows=[]
    for arg in args:
        addr,sep,src=arg.partition('=')
        require(sep and addr in addresses,'IP LAN no incluida al instalar')
        candidates=[d for d,v in present if v==addr]
        require(len(candidates)==1,'Interfaz ausente o ambigua')
        dev=candidates[0]
        r=dict(dev=dev,addr=addr,src=src,zone=zone(dev))
        if shared:r['target']=str(ip.IPv4Interface(addresses[0]).ip)
        _,n=parse_row(r)
        require(not allowed or any(n.subnet_of(x) for x in allowed),'Origen no autorizado por AdGuard')
        r['src']=str(n)
        rows.append(r)
    validate(rows)
    return rows

def actions(row,proto,port):
    a,n=parse_row(row)
    require(1024<=port<=65535,'Puerto no válido')
    gw=str(a.ip)
    target=row.get('target',gw)
    def base(destination):
        return ['-i',row['dev'],'-s',str(n),'-d',destination+'/32','-p',proto,'--dport']
    allow=('filter',row['zone'],base(target)+[str(port),'-m','conntrack','--ctdir','ORIGINAL',
           '--ctorigdst',gw,'--ctorigdstport','53']+['-j','ACCEPT'])
    redirect=('nat','PREROUTING',base(gw)+['53']+['-j','DNAT','--to-destination',f'{target}:{port}'])
    return allow,redirect

def chain_id(rule):
    """Use a scoped chain instead of attaching a foreign comment to a UniFi rule."""
    table, parent, opts = rule
    kind = 'TS' if parent == 'OUTPUT' else 'LAN' if table == 'nat' else 'ACL'
    # The label is stable across reboot, update and recovery. The full rules,
    # including match conditions, are still checked before use or deletion.
    raw = json.dumps([table, parent, opts], separators=(',', ':')).encode('ascii')
    return 'UCGF_' + kind + '_' + hashlib.sha256(raw).hexdigest()[:16]


def link(rule):
    table, parent, opts = rule
    return table, parent, opts[:opts.index('-j')] + ['-j', chain_id(rule)]


def exact(rule):
    table, chain, opts = rule
    return ipt(table, '-C', chain, *opts, absent=True) is not None


def inventory(table):
    """Collect just the definitions and references in our own namespace."""
    state = {}
    for line in ipt(table, '-S').splitlines():
        if 'UCGF_' not in line:
            continue
        row = shlex.split(line)
        if len(row) < 2:
            continue
        if row[0] == '-N' and row[1].startswith('UCGF_'):
            state.setdefault(row[1], [0, 0, 0])[0] += 1
        if row[0] != '-A':
            continue
        if row[1].startswith('UCGF_'):
            state.setdefault(row[1], [0, 0, 0])[1] += 1
        for jump in ('-j', '-g'):
            if jump in row:
                index = row.index(jump) + 1
                if index < len(row) and row[index].startswith('UCGF_'):
                    state.setdefault(row[index], [0, 0, 0])[2] += 1
    return state


def inspect_rule(rule, state=None):
    """Check both sides of a jump, including empty chains left by an interruption."""
    table, _, opts = rule
    name = chain_id(rule)
    if state is None:
        state = inventory(table)
    if name not in state:
        return False, False, False
    defined, children, links = state[name]
    require(defined == 1 and children <= 1 and links <= 1 and
            (not children or exact((table, name, opts))) and
            (not links or exact(link(rule))),
            'Hay una cadena DNS modificada o una referencia ajena · ' + name)
    return True, bool(children), bool(links)


def exists(rule, state=None):
    return all(inspect_rule(rule, state))


def reserve(rule, state):
    table, _, _ = rule
    require(chain_id(rule) not in state,
            'Ya existe una cadena para ese origen · ' + chain_id(rule))
    # Also validate DNAT and owner/conntrack match support before writing state.
    require(not exact(rule), 'Ya existe una regla directa para ese origen')


def detach(rule, state=None):
    # Detach our exact hook first, even if a different rule was added to the
    # child. Never flush a chain, remove by line number or alter foreign rules.
    table = rule[0]
    if state is not None and chain_id(rule) not in state:
        return
    entry = link(rule)
    for _ in range(4):
        if not exact(entry):
            break
        ipt(table, '-D', entry[1], *entry[2])


def retire(rule, state=None):
    table, _, opts = rule
    name = chain_id(rule)
    defined, ready, connected = inspect_rule(rule, state)
    if not defined:
        return
    require(not connected, 'No se pudo retirar el enlace de DNS · ' + name)
    if ready:
        ipt(table, '-D', name, *opts)
    ipt(table, '-X', name)


def remove(rule, state=None):
    if state is None:
        state = inventory(rule[0])
    if chain_id(rule) in state:
        detach(rule, state)
        retire(rule)


def ensure(rule, position=None, state=None):
    table, parent, opts = rule
    name = chain_id(rule)
    defined, ready, connected = inspect_rule(rule, state)
    if not defined:
        ipt(table, '-N', name)
    if not ready:
        # Keep every restriction in both the parent and the child. Even a
        # detached chain may only act on the precise, authorized traffic.
        ipt(table, '-A', name, *opts)
    if not connected:
        _, _, entry = link(rule)
        if position:
            ipt(table, '-I', parent, str(position), *entry)
        else:
            ipt(table, '-A', parent, *entry)

def clean(rows,port):
    """Stop forwarding all VLANs first. Inspect each table once per phase."""
    errors=(OSError,ValueError,RuntimeError,sp.TimeoutExpired)
    failures=[]
    pairs=[actions(row,proto,port) for row in rows for proto in PROTOS]
    for phase in (detach,retire):
        for table,index in (('nat',1),('filter',0)):
            try:
                state=inventory(table)
            except errors as e:
                # A failed inventory must not prevent an exact-match removal.
                failures.append(str(e))
                state=None
            for pair in pairs:
                try:phase(pair[index],state)
                except errors as e:failures.append(str(e))
    require(not failures,'No se pudo retirar todo el DNS gestionado')

def check_policy(rows,port,apply=False,verify=False):
    validate(rows)
    if 'target' in rows[0]:
        require((D/'address').read_text().strip()==rows[0]['addr'],'Ha cambiado la LAN que sirve el DNS')
    devs=available()
    nat=ipt('nat','-S','PREROUTING').splitlines()
    require(not any(OLD_TAG in l for l in nat),'Quedan reglas del gestor anterior. Revisa el DNS antes de continuar.')
    order=[shlex.split(line) for line in nat]
    own=[i for i,r in enumerate(order) if len(r)>=4 and r[-2]=='-j' and r[-1].startswith('UCGF_LAN_')]
    allowed={chain_id(actions(row,proto,port)[1]) for row in rows for proto in PROTOS}
    require(all(order[i][-1] in allowed for i in own),'Hay reglas DNS de otra selección. Revisa los orígenes antes de continuar.')
    data={table:inventory(table) for table in ('nat','filter')}
    # Ignore comment text that merely mentions a native jump.
    native=[i for i,r in enumerate(order) if r[:2]==['-A','PREROUTING'] and
            r[-2:]==['-j','UBIOS_PREROUTING_JUMP'] and
            (len(r)==4 or (len(r)==8 and r[2:5]==['-m','comment','--comment']))]
    require(len(native)==1,'No se pudo verificar el orden de las reglas nativas de UniFi')
    require(not own or min(own)>native[0],'Las reglas nativas de UniFi deben tener prioridad')
    for row in rows:
        dev=row['dev']
        require([d for d,v in devs if v==row['addr']]==[dev] and zone(dev)==row['zone'],
                f'Ha cambiado la LAN o su zona · {dev}')
        for proto in PROTOS:
            pos=privilege(row['zone'],proto)
            allow,nat_rule=actions(row,proto,port)
            if apply:
                if pos: ensure(allow,pos,data['filter'])
                else: remove(allow,data['filter'])
                ensure(nat_rule,state=data['nat'])
            elif verify:
                present = exists(allow,data['filter']) if pos else chain_id(allow) not in data['filter']
                require(exists(nat_rule,data['nat']) and present,'Reglas incompletas')
            else:
                reserve(nat_rule,data['nat'])
                reserve(allow,data['filter'])

def probe(host,port,tcp):
    # Marker DNS A used exclusively to check the local filter.
    xid=os.urandom(2)
    query=xid+b'\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x09ucg-block\x04test\x00\x00\x01\x00\x01'
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as s:
        s.settimeout(1.3)
        s.connect((host,port))
        if tcp:
            s.sendall(len(query).to_bytes(2,'big')+query)
            size=int.from_bytes(s.recv(2,socket.MSG_WAITALL),'big')
            require(48<=size<=1024,'Longitud de respuesta DNS no válida')
            out=s.recv(size,socket.MSG_WAITALL)
        else:
            s.sendall(query)
            out=s.recv(1024)
        require(len(out)>=48 and out[:2]==xid and out[2]&0x80 and not out[3]&15 and out[4:8]==b'\0\1\0\1'
                and out[12:32]==query[12:] and out[32:38]==b'\xc0\x0c\0\1\0\1'
                and out[42:48]==b'\0\4\0\0\0\0','No se ha podido confirmar el bloqueo DNS')

def healthy(rows,port):
    command('systemctl','is-active','--quiet','ucgf-adguard.service')
    listeners=set()
    for line in command('ss','-H','-lntu').splitlines():
        cols=line.split()
        if len(cols)>=5:
            listeners.add((cols[0],cols[4]))
    for r in rows:
        host=r.get('target',str(parse_row(r)[0].ip))
        require(all((p,f'{host}:{port}') in listeners for p in PROTOS),'AdGuard no escucha en la LAN elegida')
    # In single-client mode the gateway's LAN address is not an allowed client.
    # Check filtering via loopback, then confirm port 53 from the actual client.
    for tcp in (False,True):probe('127.0.0.1',port,tcp)

def rate_summary(text):
    """Read only two integers from canonical AdGuard output. Do not echo YAML."""
    names = ('ratelimit','ratelimit_subnet_len_ipv4')
    if text.lstrip().startswith('{'):
        try:
            section = json.loads(text).get('dns')
        except (ValueError,TypeError,AttributeError,RecursionError):
            return ''
        if not isinstance(section,dict):
            return ''
        values = [section.get(n) for n in names]
    else:
        # AdGuard writes a top-level dns mapping with space-indented keys.
        # Unknown layouts, aliases and duplicate keys are left to the web UI.
        lines = text.splitlines()
        if lines.count('dns:') != 1:
            return ''
        seen = {}
        width = 0
        for line in lines[lines.index('dns:')+1:]:
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            if not line.startswith(' '):
                break
            depth = len(line)-len(line.lstrip(' '))
            width = width or depth
            if depth < width:
                return ''
            if depth > width:
                continue
            key, _, value = line.strip().partition(':')
            if key in names:
                if key in seen or not re.fullmatch('[0-9]{1,10}',value.strip()):
                    return ''
                seen[key] = int(value.strip())
        values = [seen.get(n) for n in names]
    quota,prefix = values
    if type(quota) is not int or type(prefix) is not int or not (0 <= quota < 2**32 and 0 <= prefix <= 32):
        return ''
    if quota == 0:
        return 'Aviso · AdGuard tiene desactivado el límite de consultas UDP.'
    if prefix == 32:
        return f'AdGuard · {quota} consultas UDP por segundo para cada IPv4.'
    return (f'Aviso · AdGuard comparte {quota} consultas UDP por segundo en cada subred IPv4 /{prefix}.\n'
            '  Un equipo puede agotar la cuota de los demás. Revisa el prefijo en Ajustes → DNS.')


def show_rate():
    config = D/'agh/AdGuardHome.yaml'
    if config.is_symlink() or not config.is_file() or config.stat().st_size > 8*1024*1024:
        return
    line = rate_summary(config.read_text(encoding='utf-8'))
    if line:
        print(line)

def main(action,*args):
    os.umask(0o077)
    if action=='quota':
        show_rate()
        return
    port=int((D/'ports.conf').read_text().split()[0])
    if action in ('preview','prepare'):
        require(not FILE.exists() and not FILE.is_symlink() and not (D/'scope').exists(),'Retira primero el alcance actual')
        rows=plan(args)
        healthy(rows,port)
        check_policy(rows,port)
        for row in rows:
            gw=str(parse_row(row)[0].ip)
            print(row['dev'],row['src'],'→',gw+':53','→',row.get('target',gw)+':'+str(port),row['zone'])
        if action=='prepare':
            temp=FILE.with_name('.lan.json.'+os.urandom(8).hex())
            try:
                with temp.open('x') as out:
                    json.dump(rows,out)
                    out.flush()
                    os.fsync(out.fileno())
                os.link(temp,FILE)
            finally:
                temp.unlink(missing_ok=True)
        return
    require(not FILE.is_symlink(),'Configuración DNS no válida')
    rows=json.loads(FILE.read_text())
    validate(rows)
    if action=='verify':
        check_policy(rows,port,verify=True)
    elif action=='clear':
        clean(rows,port)
    elif action=='watch':
        last=''
        while FILE.exists():
            try:
                healthy(rows,port)
                check_policy(rows,port,apply=True)
                if last:print('DNS local recuperado',flush=True)
                last=''
            except (OSError,ValueError,RuntimeError,sp.TimeoutExpired) as e:
                clean(rows,port)
                if str(e)!=last:print('DNS nativo activo ·',e,flush=True)
                last=str(e)
            time.sleep(3 if last else 15)
    else:
        raise ValueError('Acción DNS desconocida')

if __name__=='__main__':
    try: main(*sys.argv[1:])
    except (OSError,ValueError,RuntimeError,sp.TimeoutExpired) as err:
        sys.exit(f'DNS · {err}')
