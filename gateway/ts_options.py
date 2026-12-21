#!/usr/bin/env python3
"""Opciones del nodo. Nunca enviar las preferencias completas por SSH."""
from __future__ import annotations
import ipaddress as ip
import json
from pathlib import Path
import re
import shlex
import subprocess as sp
import sys
import time

C = Path('/data/ucg-fiber/current')
SOCK = '/run/ucg-fiber/ts.sock'
PROTECTED = ('--accept-dns=false', '--accept-routes=false', '--netfilter-mode=off', '--ssh=false')
PRIVATE = tuple(map(ip.ip_network, ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')))
DEFAULTS = {'0.0.0.0/0','::/0'}
HOST = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'

def require(yes, reason):
    if not yes: raise ValueError(reason)

def run(*args, timeout=12):
    result=sp.run(args, text=True, capture_output=True, timeout=timeout)
    require(result.returncode == 0, 'No se pudo completar la operación. Revisa el estado de Tailscale en el gateway.')
    return result.stdout

def ts(*args, **kwargs):
    return run(str(C/'tailscale'), '--socket='+SOCK, *args, **kwargs)

def checked_networks(routes):
    require(len(routes)<=16,'Admite hasta 16 redes.')
    nets=[]
    for raw in routes:
        n=ip.IPv4Network(raw, strict=True)
        require(n.prefixlen>=16 and any(n.subnet_of(p) for p in PRIVATE),'Solo LAN privadas IPv4 /16 o más específicas.')
        require(not any(n.overlaps(old) for old in nets),'Hay redes repetidas o solapadas.')
        nets.append(n)
    return nets

def connected(nets):
    if not nets: return
    inventory=[v.split() for v in run(str(C/'manage'),'lan-records').splitlines() if v.strip()]
    rules=[shlex.split(line) for line in run('iptables','-w','3','-S','UBIOS_INPUT_USER_HOOK').splitlines()]
    for n in nets:
        interfaces=[d for d,a in inventory if n.subnet_of(ip.IPv4Interface(a).network)]
        require(len(interfaces)==1 and sum(1 for dev,a in inventory if dev==interfaces[0])==1,
                f'La red {n} no pertenece a una única LAN del gateway.')
        matches=[]
        for r in rules:
            if r[:4]!=['-A','UBIOS_INPUT_USER_HOOK','-i',interfaces[0]]:continue
            if r[4:7]==['-m','comment','--comment']:r=r[:4]+r[8:]
            if len(r)==6 and r[-2]=='-j':matches.append(r[-1])
        require(len(matches)==1 and re.fullmatch(r'UBIOS_(?:LAN|GUEST|CUSTOM[0-9]+)_LOCAL_USER',matches[0]),
                f'No se puede confirmar la zona local de {n}.')

def public(state,prefs):
    require(state in ('Running','NeedsLogin','NeedsMachineAuth','Starting','Stopped','NoState'),
            'Estado desconocido de Tailscale.')
    name=prefs.get('Hostname','')
    require(isinstance(name,str) and (not name or re.fullmatch(HOST,name)), 'Nombre del nodo no reconocido.')
    for key in ('ShieldsUp','RunSSH','CorpDNS','RouteAll'):
        require(type(prefs.get(key)) is bool,'Preferencias de Tailscale incompletas.')
    raw=prefs.get('AdvertiseRoutes') or []
    require(isinstance(raw,list) and all(isinstance(s,str) for s in raw),'Formato de rutas desconocido.')
    exit_routes=set(raw)&DEFAULTS
    require(not exit_routes or exit_routes==DEFAULTS,'El nodo tiene un anuncio de salida incompleto.')
    routes=checked_networks([s for s in raw if s not in DEFAULTS])
    connector=prefs.get('AppConnector',{})
    protected=(not prefs['CorpDNS'] and not prefs['RouteAll'] and not prefs['RunSSH'] and
               type(prefs.get('NetfilterMode')) is int and prefs['NetfilterMode']==0 and
               not prefs.get('ExitNodeID') and not prefs.get('ExitNodeIP') and
               not prefs.get('AdvertiseConnector') and isinstance(connector,dict) and
               connector.get('Advertise',False) is False)
    return dict(state=state, hostname=name, incoming=not prefs['ShieldsUp'],
                subnets=[str(n) for n in routes], exit_node=bool(exit_routes), protected=protected)

def info():
    status=json.loads(ts('status','--json'))
    return public(status.get('BackendState'),json.loads(ts('debug','prefs')))

def report():
    """Separate what we advertise from the access seen by this node. Avoid peer data."""
    status=json.loads(ts('status','--json'))
    prefs=json.loads(ts('debug','prefs'))
    cur=public(status.get('BackendState'),prefs)
    print(json.dumps(cur))
    if cur['state']!='Running':return
    node=status.get('Self') or {}
    if node.get('Online') is not True:
        print('Conexión al servicio de Tailscale pendiente de confirmar.')
    if cur['subnets']:
        primary=set(node.get('PrimaryRoutes') or [])
        for route in cur['subnets']:
            role='principal' if route in primary else 'sin confirmar como principal · comprueba aprobación o respaldo'
            print('Red anunciada ·',route,'·',role)
    if cur['exit_node']:
        ok=node.get('ExitNodeOption') is True
        print('Salida anunciada ·', 'aprobada' if ok else 'pendiente de confirmar en el panel')
        try:
            if not run('ip','-6','route','show','default').strip():
                print('No hay ruta IPv6 predeterminada en la tabla principal. Comprueba la salida IPv6 por separado.')
        except (OSError,ValueError,sp.SubprocessError):
            print('Salida IPv6 sin comprobar.')
    if node.get('KeyExpiry'):
        print('La clave del nodo tiene fecha de caducidad. Revísala en Tailscale.')
    if (prefs.get('AutoUpdate') or {}).get('Apply') is True:
        print('Hay otro actualizador de Tailscale activo. Revisa las preferencias del nodo.')
    if not cur['protected']:print('Revisa los ajustes externos antes de cambiar las opciones.')

def args_for(name, nets, exit_node, incoming):
    require(not name or re.fullmatch(HOST,name),'Nombre de nodo no válido.')
    require(incoming or not (nets or exit_node),'Compartir redes o salida exige permitir conexiones entrantes.')
    return [*PROTECTED, '--shields-up='+str(not incoming).lower(),
            '--advertise-routes='+','.join(map(str,nets)),
            '--advertise-exit-node='+str(exit_node).lower()]+(['--hostname='+name] if name else [])

def wait(expected):
    for _ in range(12):
        actual=info()
        if all((actual[k]==v if k!='subnets' else sorted(actual[k])==sorted(v)) for k,v in expected.items()):
            return actual
        time.sleep(1)
    raise ValueError('El nodo no ha confirmado los cambios. Consulta su estado antes de continuar.')

def change(action,*args):
    old=info()
    if action=='ts-info':
        print(json.dumps(old))
        return
    if action=='ts-pause':
        require(old['state']=='Running','El nodo no está conectado.')
        ts('down')
        wait({'state':'Stopped'})
        print('Tailscale pausado. Se conserva la cuenta vinculada.')
        return
    require(old['protected'],'Revisa los ajustes externos de Tailscale antes de modificar el nodo.')
    if action=='ts-resume':
        require(old['state']=='Stopped','El nodo no está en pausa.')
        nets=checked_networks(old['subnets'])
        connected(nets)
        try:
            ts('up', *args_for(old['hostname'],nets,old['exit_node'],old['incoming']), '--timeout=35s', timeout=40)
            # 'up' resets AutoUpdate.Apply to the account default on some clients.
            ts('set','--auto-update=false')
            wait(dict(old,state='Running'))
        except (ValueError,OSError,sp.SubprocessError) as err:
            try:
                ts('down')
                wait({'state':'Stopped'})
            except (ValueError,OSError,sp.SubprocessError):
                raise ValueError('Reanudación incompleta. Revisa el estado del nodo y sus anuncios.') from err
            raise ValueError('No se pudo verificar la reanudación. El nodo sigue en pausa.') from err
        print('Nodo conectado con sus preferencias anteriores.')
        return
    require(action in ('routes','ts-options') and old['state']=='Running','Vincula o reanuda el nodo primero.')
    if action=='routes':
        require(len(args)==2,'Faltan los anuncios solicitados.')
        routes,exit_flag=args
        inbound_flag=str(bool(routes) or exit_flag=='true').lower()
        name=old['hostname']
    else:
        require(len(args)==4,'Faltan opciones del nodo.')
        routes,exit_flag,inbound_flag,name=args
        name=name or old['hostname']
    require(exit_flag in ('true','false') and inbound_flag in ('true','false'),'Opción de Tailscale no válida.')
    nets=checked_networks(routes.split(',') if routes else [])
    connected(nets)
    exit_node=exit_flag=='true'
    incoming=inbound_flag=='true'
    wanted=dict(old,hostname=name,subnets=list(map(str,nets)),exit_node=exit_node,incoming=incoming)
    options=args_for(name,nets,exit_node,incoming)
    if wanted!=old:
        ts('set',*options)
        try:
            wait(wanted)
        except (ValueError,OSError,sp.SubprocessError) as err:
            try:
                prev=checked_networks(old['subnets'])
                connected(prev)
                revert=args_for(old['hostname'],prev,old['exit_node'],old['incoming'])
                if not old['hostname']:revert.append('--hostname=')
                ts('set',*revert)
                wait(old)
            except (ValueError,OSError,sp.SubprocessError):
                try: ts('down')
                except (ValueError,OSError,sp.SubprocessError):
                    raise ValueError('Reversión no confirmada. Comprueba el nodo manualmente.') from err
                raise ValueError('Reversión no confirmada. Se ha pausado Tailscale por precaución.') from err
            raise ValueError('Cambios sin confirmar. Se han restaurado las opciones anteriores.') from err
    print('Opciones de Tailscale verificadas.')

if __name__=='__main__':
    try:
        if sys.argv[1:]==['report']:report()
        else:change(*sys.argv[1:])
    except (ValueError,OSError,sp.SubprocessError,KeyError,TypeError,AttributeError) as exc:
        sys.exit('Tailscale · '+(str(exc) if isinstance(exc,ValueError) and not isinstance(exc,json.JSONDecodeError)
                                 else 'No se pudo confirmar la configuración.'))

