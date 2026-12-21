#!/usr/bin/env python3
"""Asistente de UniFi Gateway. Se ejecuta en el ordenador del administrador."""
from __future__ import annotations
from contextlib import contextmanager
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
import ucg
from gateway.lan import probe

LABELS = {'both':'AdGuard Home y Tailscale','adguard':'AdGuard Home','tailscale':'Tailscale'}
def ask(prompt, default=''):
    answer=input(f'{prompt}'+(f' [{default}]' if default else '')+' > ').strip()
    return answer or default

def ask_valid(prompt, default, parse):
    """Keep earlier answers when a field is invalid. Ctrl+C and EOF still cancel."""
    while True:
        raw=ask(prompt,default)
        try:
            return parse(raw)
        except ValueError as exc:
            print(str(exc).rstrip('.')+'. Vuelve a intentarlo o cancela con Ctrl+C.')

def node_name(default):
    def parse(name):
        if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',name):
            raise ValueError('Usa un nombre de 1 a 63 letras minúsculas, dígitos o guiones, sin guiones en los extremos.')
        return name
    return ask_valid('Nombre del equipo en Tailscale',default,parse)

def choice(prompt, labels, default=1):
    print('\n'+prompt)
    for i,label in enumerate(labels,1):
        print(f'  {i}  {label}')
    while True:
        reply=ask('Elige',str(default))
        if reply in [str(i) for i in range(1,len(labels)+1)]:
            return int(reply)
        print('Escribe uno de los números de la lista.')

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
        print(f'  {n}  {a.network} · router {a.ip} · {dev} · {zone}')

def adguard_settings(facts,host):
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
    print(f'\nEl panel HTTPS se limitará a este ordenador ({peer}). Conviene reservar su IP en UniFi.')
    describe(facts,available)
    while True:
        answer=choice('¿Quién usará AdGuard al consultar la IP del router?',
                      ['Solo este ordenador para probar','Toda la red 1','Elegir varias redes','Solo servicio local y panel, sin activar el puerto 53'])
        if answer not in (2,3) or a.network.prefixlen>=16:break
        print('La red de gestión es mayor que /16. Elige solo este ordenador o el servicio local.')
    def selected(raw):
        nets=selection(raw,available)
        for net in nets:ucg.source(str(net.network),net)
        return nets
    chosen=ask_valid('Números de red, incluyendo 1','1',selected) if answer==3 else [a]
    opts=['--lan',str(a),'--panel-from',peer]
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
    print(f'\nPanel comprobado · https://{host}:{port}/ · usuario admin')
    print('El certificado es local. Antes de entrar comprueba la huella SHA-256 mostrada por el router.')

def ensure_link(before,after):
    if not before.link or not after.link:
        raise RuntimeError('No se pudo comparar la conectividad del gateway.')
    if before.link[2:]!=after.link[2:] or any(a=='yes' and b!='yes' for a,b in zip(before.link[:2],after.link[:2])):
        raise RuntimeError('Ha cambiado la conectividad, una ruta o el DNS del gateway. Comprueba Site Manager antes de continuar.')
    if 'unknown' in after.link[:2]:
        print('Conexión a la nube sin confirmar. Si usas Site Manager comprueba el panel en https://unifi.ui.com/.')
    else:
        print('La sesión TCP 8883 y el acceso HTTPS siguen disponibles. Verifica tu sesión en https://unifi.ui.com/.')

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
        print('No se ha podido confirmar el DNS desde este ordenador. Retirando las reglas nuevas.')
        ucg.execute(ssh,'dns-off')
        raise
    print(f'DNS verificado por UDP y TCP en {host}.')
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
    print('\nTailscale · '+label+' · '+(info['hostname'] or 'nombre automático'))
    print('  Permitir conexiones entrantes · '+yes(info['incoming']))
    print('  Compartir redes locales · '+(', '.join(info['subnets']) or 'ninguna'))
    print('  Ofrecer salida a Internet · '+yes(info['exit_node']))
    if info['protected']:
        print('  Se conservan el DNS, las rutas y las reglas de UniFi. Tailscale SSH desactivado.')
    else:
        print('  Hay ajustes externos. Revisa el nodo antes de hacer cambios.')

def display_status(output, *, preparing=False):
    """Render a successful status check. Keep unknown lines and warnings visible."""
    for line in output.splitlines():
        if preparing and line in ('ucgf-dns.service inactive / disabled',
                                  '· Actualizaciones de aplicaciones en modo manual'):
            # At this point neither the DNS rules nor the update policy has been applied.
            continue
        if re.fullmatch(r'UCG_LINK=(yes|unknown) (yes|unknown) (?:[0-9a-f]{64}|unknown) (?:[0-9a-f]{64}|unknown)',line):
            tcp,web=line.partition('=')[2].split()[:2]
            print('Conexión TCP 8883 · '+('detectada' if tcp=='yes' else 'sin confirmar')+
                  ' · HTTPS · '+('correcto' if web=='yes' else 'sin confirmar'))
            continue
        if preparing and re.fullmatch(r'(?:udp|tcp) [0-9.]+(?:%[a-zA-Z0-9_.-]+)?:[0-9]+',line):
            # Show individual socket bindings only in diagnostics.
            continue
        if line.startswith('{'):
            try:info=ucg.ts_info(line)
            except ValueError:pass
            else:
                ts_summary(info)
                continue
        if line.startswith('[{'):
            try:
                networks=json.loads(line)
                if not all(isinstance(row,dict) and set(row)=={'dev','addr','src','zone'} and
                           all(isinstance(v,str) for v in row.values()) for row in networks):raise ValueError()
                pairs=[]
                for row in networks:
                    addr=ucg.lan(row['addr'])
                    pairs.append(f"  {ucg.source(row['src'],addr)} → {addr.ip}")
            except ValueError:pass
            else:
                print('Orígenes configurados para DNS en el puerto 53')
                print(*pairs,sep='\n')
                continue
        print(line)


def wizard_status(ssh, *, preparing=False):
    print('Comprobando los servicios instalados…',flush=True)
    ucg.execute(ssh,'status',status_view=lambda output:display_status(output,preparing=preparing))


def ts_advanced(run,facts,host,info,new):
    name=node_name('unifi-gateway' if new else info['hostname'])
    print('Permitir entradas deja que los equipos autorizados por tu política de Tailscale inicien conexiones.')
    print('Para compartir redes o servir de salida hay que permitirlas. No se abre ningún puerto en la WAN.')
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
    print('\nConfiguración propuesta')
    if new:print('El nodo se vinculará cuando apruebes el enlace de Tailscale.')
    ts_summary(wanted,proposal=True)
    if not new and wanted==info:
        print('Las opciones ya coinciden.')
        return
    if info['subnets'] or info['exit_node']:
        print('Esta selección sustituirá los anuncios actuales, incluidos los que hayas omitido.')
    if selected or exit_node:
        print('Revisa los permisos, posibles redes solapadas y Site Magic. Una política de aprobación automática puede activar los anuncios inmediatamente.')
    if exit_node:
        print('Otros equipos autorizados podrán salir a Internet con la IP pública de este gateway.')
    word='ANUNCIAR' if selected or exit_node else 'APLICAR'
    if ask('Para confirmar escribe '+word)!=word:
        print('Cancelado. Se conserva la configuración anterior.')
        return
    if new:ts_login(run,name)
    options=['--hostname',name]
    if incoming:options.append('--allow-incoming')
    if exit_node:options.append('--exit-node')
    for subnet in selected:options+=['--subnet',subnet]
    run('ts-options',*options)
    if selected or exit_node:
        print('Comprueba las aprobaciones en https://login.tailscale.com/admin/machines y prueba desde fuera de tu LAN.')
    if selected and facts.apps=='both':
        print('Si usas la IP del gateway como DNS remoto, revisa «DNS de Tailscale con AdGuard» en mantenimiento.')

def ts_login(run,name):
    print('Si aparece el aviso «netfilter=off», es el modo previsto. UniFi gestiona el cortafuegos.')
    print('Abre el enlace privado de esta terminal y autoriza el nodo. No compartas el enlace.')
    run('login','--hostname',name)

def tailscale(run,facts,host,existing=False):
    initial=dict(state='NeedsLogin',hostname='unifi-gateway',incoming=False,subnets=[],exit_node=False,protected=True)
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
    print('Solo para clientes de Tailscale que consultan el puerto 53 de la IP de gestión del gateway.')
    print('Comprueba primero la subred en Tailscale. El DNS de la cuenta y el de UniFi se mantienen.')
    choice_id=choice('DNS de Tailscale con AdGuard',[
        'Consultar estado','Activar filtrado por Tailscale','Retirar este filtrado','Volver sin cambios'])
    if choice_id==4:return
    if choice_id==1:
        run('tsdns-status')
        return
    print('Esta operación puede reiniciar Tailscale unos segundos. Hazla desde la LAN.')
    if choice_id==2:
        print('Se verificarán la red anunciada y el grupo del proceso. Solo se redirige el DNS de ese proceso al gateway.')
    word='FILTRAR' if choice_id==2 else 'RETIRAR'
    if ask('Para confirmar escribe '+word)==word:
        run('tsdns-on' if choice_id==2 else 'tsdns-off')

def maintenance(ssh,run,facts,host,offline=False,dns_setup=None):
    print('\nHay una instalación de '+LABELS[facts.apps]+'.')
    menu=[('Estado y diagnóstico','status',''),('Reparar después de un reinicio o actualización','repair','REPARAR')]
    if not facts.custom:
        if not offline:menu.append(('Actualizar conservando selección y datos','update','ACTUALIZAR'))
        menu.extend([('Volver a la versión anterior','rollback','VOLVER'),
                     ('Desinstalar y conservar datos','uninstall','DESINSTALAR')])
        if facts.apps!='tailscale':menu.append(('Retirar las reglas DNS del puerto 53','dns-off','RETIRAR'))
    if facts.apps!='adguard':menu.append(('Configuración de Tailscale','ts',''))
    if not facts.custom and dns_setup:menu.append(('Activar el DNS de las redes ya configuradas','activate',''))
    if not facts.custom and facts.updates:menu.append(('Actualizar aplicaciones y elegir frecuencia','apps',''))
    if not facts.custom and facts.apps=='both' and facts.tsdns:
        menu.append(('DNS de Tailscale con AdGuard','tsdns',''))
    if offline:print('Para actualizar el programa, usa el comando de instalación de la versión nueva.')
    menu.append(('Salir','exit',''))
    label,act,word=menu[choice('¿Qué quieres hacer?',[m[0] for m in menu])-1]
    if act=='exit':return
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
        print('Los servicios pueden reiniciarse. Usa la consola desde la red local y espera a que termine la operación.')
    if act in ('uninstall','dns-off','rollback'):
        print('Comprueba primero el DNS alternativo de los clientes. Volver atrás recupera también los ajustes de AdGuard de la copia anterior.')
    if word and ask(f'{label}. Para confirmar escribe {word}')!=word:return
    run(act)
    if act not in ('status','uninstall'):
        run('status')
        ensure_link(facts,run('doctor'))

def wizard(host,port,apps,ssh):
    def run(*args):
        if args==('status',):return wizard_status(ssh)
        return ucg.main(['--host',host,'--ssh-port',port,'--apps',apps,*args],connection=ssh)
    facts=run('doctor')
    if facts.existing:
        return maintenance(ssh,run,facts,host)
    opts,scopes=([],[]) if apps=='tailscale' else adguard_settings(facts,host)
    if scopes and not facts.gateway_python:
        raise ValueError('El DNS de red necesita Python 3.9 o posterior en el gateway. Puedes elegir solo el panel local.')
    run('plan',*opts)
    print(f'\nVas a instalar {LABELS[apps]} en {host}. Se hará primero una prueba aislada.')
    if scopes:
        print('El puerto 53 se activará solo para las redes elegidas. Se mantienen las políticas previas de UniFi.')
        print('En invitados se permite el DNS traducido tras la regla nativa del puerto 53.')
    print('No se modifican los ajustes de WAN, el DNS de la consola ni DHCP.')
    if facts.gateway_python:print('Las aplicaciones se actualizarán cada 24 h. Puedes pasar a modo manual desde el menú.')
    if apps!='tailscale':print('Se generará una contraseña para admin. Evita grabar la pantalla.')
    if ask('Escribe INSTALAR para continuar')!='INSTALAR':
        print('Cancelado antes de instalar.')
        return
    run('trial')
    password=secrets.token_urlsafe(21) if apps!='tailscale' else None
    try:
        ucg.generated_password=password
        run('install',*opts)
    finally:
        ucg.generated_password=None
    if password:
        print('Nueva cuenta de AdGuard Home · admin')
        print('Contraseña · '+password)
        print('Guárdala ahora. Esta contraseña solo se muestra una vez.')
    wizard_status(ssh,preparing=True)
    ensure_link(facts,run('doctor'))
    if facts.gateway_python:run('updates-on')
    if apps!='tailscale':
        verify_https(ssh,host)
        if scopes:enable_dns(ssh,host,scopes,facts,lambda:run('doctor'))
    if apps!='adguard':
        tailscale(run,facts,host)
        ensure_link(facts,run('doctor'))
    print('Instalación verificada. Puedes volver a ejecutar este mismo asistente para mantenimiento.')

def main():
    os.umask(0o077)
    print('UniFi App Store · '+ucg.VERSION+' · OS 6.0.19 y Network 11.1.61 local')
    print('Proyecto comunitario. El acceso por consola puede afectar a la garantía.')
    print('Guarda una copia de UniFi y conserva acceso local y un DNS alternativo. Necesitas SSH de la consola.')
    for tool in ('ssh','curl'):
        if not shutil.which(tool): raise ValueError('Falta '+tool)
    host,port=endpoint(ask('IP del gateway (puedes añadir el puerto SSH tras la IP, por ejemplo 192.168.1.1:2222)',suggest()))
    n=choice('¿Qué quieres instalar? Si ya está instalado, se abrirá el mantenimiento.',list(LABELS.values()))
    apps=list(LABELS)[n-1]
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
        sys.exit(f'Asistente detenido · {e}')

