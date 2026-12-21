#!/usr/bin/env python3
"""DNS IPv4 solicitado al gateway. Mantiene primero las reglas de UniFi."""
from __future__ import annotations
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
TAG = 'ucgf-dns-lan-v2'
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
    tag=['-m','comment','--comment',TAG]
    allow=('filter',row['zone'],base(target)+[str(port),'-m','conntrack','--ctdir','ORIGINAL',
           '--ctorigdst',gw,'--ctorigdstport','53']+tag+['-j','ACCEPT'])
    redirect=('nat','PREROUTING',base(gw)+['53']+tag+['-j','DNAT','--to-destination',f'{target}:{port}'])
    return allow,redirect

def exists(rule):
    table,chain,opts=rule
    return ipt(table,'-C',chain,*opts,absent=True) is not None

def remove(rule):
    table,chain,opts=rule
    while exists(rule):
        ipt(table,'-D',chain,*opts)

def ensure(rule,position=None):
    if not exists(rule):
        table,chain,opts=rule
        if position:
            ipt(table,'-I',chain,str(position),*opts)
        else:
            ipt(table,'-A',chain,*opts)

def clean(rows,port):
    failures=[]
    for row in rows:
        for proto in PROTOS:
            for rule in reversed(actions(row,proto,port)):
                try: remove(rule)
                except (RuntimeError,sp.TimeoutExpired) as e: failures.append(str(e))
    require(not failures,'No se pudo retirar todo el DNS gestionado')

def check_policy(rows,port,apply=False,verify=False):
    validate(rows)
    if 'target' in rows[0]:
        require((D/'address').read_text().strip()==rows[0]['addr'],'Ha cambiado la LAN que sirve el DNS')
    devs=available()
    nat=ipt('nat','-S','PREROUTING').splitlines()
    own=[i for i,l in enumerate(nat) if TAG in l]
    native=[i for i,l in enumerate(nat) if '-j UBIOS_PREROUTING_JUMP' in l]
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
                if pos: ensure(allow,pos)
                else: remove(allow)
                ensure(nat_rule)
            elif verify:
                require(exists(nat_rule) and bool(pos)==exists(allow),'Reglas incompletas')
            else:
                require(not exists(nat_rule) and not exists(allow),'Ya hay una regla para ese origen')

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

def main(action,*args):
    os.umask(0o077)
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

