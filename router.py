#!/usr/bin/env python3
"""Menú ejecutado en el gateway. Comparte las comprobaciones del cliente SSH."""
from __future__ import annotations
import argparse
import getpass
import hashlib
import ipaddress as ip
import os
from pathlib import Path
import secrets
import shutil
import signal
import ssl
import subprocess as sp
import sys
import tempfile
import warnings

import instalar as w
import ucg
from gateway.lan import probe

D=Path('/data/ucg-fiber')
OFFLINE=D/'current'/'abrir'

def select_admin(facts):
    """Debug has no reliable IP of the browser. Do not silently use the whole subnet."""
    guest='UBIOS_GUEST_LOCAL_USER'
    if not any(facts.zones[facts.addresses[str(a)][0]]!=guest for a in w.eligible_lans(facts)):
        raise ValueError('No hay una LAN de gestión única disponible para el panel. Revisa las interfaces y zonas de UniFi.')
    proposed=facts.peer
    while True:
        raw=proposed or w.ask('IP local del ordenador que podrá abrir el panel de AdGuard')
        try:
            client=ip.IPv4Address(raw)
            choices=[ucg.lan(k) for k in facts.addresses if client in ucg.lan(k).network]
            if len(choices)!=1:raise ValueError()
            addr=choices[0]
            ucg.source(raw,addr)
            host=str(addr.ip)
            w.networks(facts,host)
        except ValueError:
            print('Elige un equipo de una LAN de gestión detectada en el router.')
            proposed=''
            continue
        if facts.zones[facts.addresses[str(addr)][0]]==guest:
            msg='No se puede utilizar invitados para el panel. Elige una IP de gestión.'
            if proposed:raise ValueError(msg)
            print(msg)
            continue
        facts.peer=str(client)
        return host

def local_host(facts):
    if facts.existing and (D/'address').is_file():
        return str(ucg.lan((D/'address').read_text().strip()).ip)
    for k in facts.addresses:
        if len(facts.addresses[k])==1 and facts.zones.get(facts.addresses[k][0])=='UBIOS_LAN_LOCAL_USER':
            return str(ucg.lan(k).ip)
    if facts.addresses:return str(ucg.lan(next(iter(facts.addresses))).ip)
    raise ValueError('No se pudo identificar una LAN IPv4 local del gateway.')

def panel_details(new_password=None):
    if not (D/'panel.conf').is_file():return
    address,src=(D/'panel.conf').read_text().split()
    port=ucg.port((D/'ports.conf').read_text().split()[2])
    url=f'https://{ucg.lan(address).ip}:{port}/'
    print('\nAdGuard Home')
    print('  Panel · '+url)
    print('  Acceso permitido desde '+src)
    if new_password is not None:
        print('  Usuario · admin')
        print('  Contraseña · '+new_password)
        print('  Guárdala ahora en un gestor de contraseñas. No grabes ni compartas esta pantalla.')
    else:
        print('  Se conservan el usuario y la contraseña de esta instalación.')
    try:
        der=ssl.PEM_cert_to_DER_cert((D/'tls/cert.pem').read_text(encoding='ascii'))
        if not der:raise ValueError()
    except (OSError,ValueError):
        print('  No se pudo leer el certificado. Revisa Estado y diagnóstico antes de entrar.')
    else:
        print('  Huella SHA-256 del certificado')
        print('  '+hashlib.sha256(der).hexdigest().upper())
        print('  Comprueba que coincida en el navegador antes de iniciar sesión.')

def apply_dns(scopes,before,run):
    ucg.execute([],'lan-preview',scopes)
    ucg.execute([],'lan-on',scopes)
    try:
        port=ucg.port((D/'ports.conf').read_text().split()[0])
        for tcp in (False,True):probe('127.0.0.1',port,tcp)
        for domain in ('example.org','unifi.ui.com'):w.check_domain('127.0.0.1',domain,port)
        w.ensure_link(before,run('doctor'))
    except BaseException:
        print('No se pudo validar el DNS local. Retirando las reglas nuevas.')
        ucg.execute([],'dns-off')
        print('AdGuard sigue instalado. Tras revisar los servidores DNS en el panel, elige «Activar el DNS de las redes ya configuradas».')
        raise
    print('El servicio y las reglas locales han pasado las pruebas.')
    print('Comprueba el puerto 53 desde cada LAN elegida.')
    for entry in scopes:
        if '=' not in entry:continue
        gateway,origin=entry.split('=')
        print(f'  {origin} → {gateway.split("/")[0]}')
    print('DHCP se mantiene. Si solo elegiste este ordenador, el resto de clientes conserva el DNS nativo.')

def reenable(facts,run):
    endpoints=[ucg.lan((D/'address').read_text().strip())]
    if (D/'extra-lans').exists():
        endpoints.extend(ucg.lan(line) for line in (D/'extra-lans').read_text().split())
    ucg.validate_lans(endpoints)
    admitted=[]
    if (D/'allowed-dns').exists():
        admitted=[ip.IPv4Network(raw) for raw in (D/'allowed-dns').read_text().split()]
    scopes=['--shared-listener']
    for net in endpoints:
        matches=[n for n in admitted if n.subnet_of(net.network)] if admitted else [net.network]
        if len(matches)!=1:
            raise ValueError('Hay varias excepciones o falta un origen en una red. Revisa los alcances con lan-preview.')
        scopes.append(str(net)+'='+ucg.source(str(matches[0]),net))
    ucg.execute([],'lan-preview',scopes)
    if w.ask('Para activar estos orígenes y puertos escribe ACTIVAR')=='ACTIVAR':
        apply_dns(scopes,facts,run)

def maintenance(run,facts,host,installed):
    dns_setup=None
    if (facts.apps!='tailscale' and (D/'address').is_file() and (D/'current/lan.py').is_file()
            and not (D/'scope').exists() and not (D/'lan.json').exists()):
        dns_setup=lambda:reenable(facts,run)
    w.maintenance([],run,facts,host,offline=installed,dns_setup=dns_setup)
    if (D/'enabled').is_file() and (D/'current/abrir').is_file():
        if facts.apps!='tailscale':panel_details()
        print('Para volver al menú ejecuta '+str(OFFLINE))

def wizard(installed=False):
    exists=D.exists() or D.is_symlink()
    if installed and not exists:raise ValueError('Falta la instalación guardada.')
    apps='both'
    if not exists:
        apps=list(w.LABELS)[w.choice('¿Qué quieres instalar?',list(w.LABELS.values()))-1]
    facts=ucg.execute([],'doctor',(apps,),data=(ucg.GATEWAY/'manage').read_bytes())
    if exists!=facts.existing:raise ValueError('El estado local ha cambiado. Repite el diagnóstico.')
    if facts.existing:apps=facts.apps
    host=local_host(facts) if exists or apps=='tailscale' else select_admin(facts)
    def run(*args):
        if args==('status',):return w.wizard_status([])
        return ucg.main(['--host',host,'--apps',apps,*args],connection=[])
    if facts.existing:return maintenance(run,facts,host,installed)
    opts,scopes=([],[]) if apps=='tailscale' else w.adguard_settings(facts,host)
    run('plan',*opts)
    verb='Se instalarán ' if apps=='both' else 'Se instalará '
    print('\n'+verb+w.LABELS[apps]+'.')
    print('Primero se comprobarán los archivos y se realizará una prueba aislada.')
    if scopes:print('Las consultas al puerto 53 de las redes elegidas pasarán por AdGuard.')
    print('Se mantienen la WAN, el DNS del gateway y la configuración de DHCP.')
    print('Actualizaciones estables automáticas cada 24 h. Puedes cambiarlas a manuales en el menú.')
    if apps!='tailscale':print('Se generará una contraseña para admin. Se mostrará una sola vez. Evita grabar la pantalla.')
    if w.ask('Escribe INSTALAR para continuar')!='INSTALAR':
        print('Cancelado antes de instalar.')
        return
    print('\n1 de 3 · Descarga, verificación y prueba aislada',flush=True)
    if apps!='adguard':
        print('El aviso «netfilter=off» es normal. UniFi gestiona el cortafuegos.',flush=True)
    run('trial')
    password=secrets.token_urlsafe(21) if apps!='tailscale' else None
    installed_here=False
    try:
        print('\n2 de 3 · Instalación y comprobación de los servicios',flush=True)
        if password:ucg.generated_password=password
        run('install',*opts)
        installed_here=True
        ucg.generated_password=None
        w.wizard_status([],preparing=True)
        w.ensure_link(facts,run('doctor'))
        print('\n3 de 3 · Actualizaciones y opciones de red',flush=True)
        run('updates-on')
        if scopes:apply_dns(scopes,facts,run)
        if apps!='adguard':
            w.tailscale(run,facts,host)
            w.ensure_link(facts,run('doctor'))
            try:info=run('ts-info')
            except (OSError,ValueError,sp.SubprocessError):
                print('Estado de Tailscale sin confirmar. Revísalo en Estado y diagnóstico.')
            else:w.ts_summary(info)
        print('\nInstalación finalizada en el gateway.')
    finally:
        ucg.generated_password=None
        if (D/'enabled').is_file():
            if password:panel_details(password if installed_here else None)
            print('Para volver al menú ejecuta '+str(OFFLINE))

def installed_paths():
    # Rollback removes the release that launched this menu. Stay in the
    # persistent parent and follow the current link for the final diagnosis.
    os.chdir(D)
    ucg.GATEWAY=D/'current'

def main():
    parser=argparse.ArgumentParser(description='UniFi App Store en el gateway')
    parser.add_argument('--installed',action='store_true')
    args=parser.parse_args()
    if os.geteuid()!=0 or sys.platform!='linux' or not Path('/run/systemd/system').is_dir() or not Path('/data').is_dir():
        raise ValueError('Ejecuta este menú como administrador en el gateway UniFi.')
    os.umask(0o077)
    if args.installed:installed_paths()
    warnings.simplefilter('error',getpass.GetPassWarning)
    for sig in (signal.SIGHUP,signal.SIGTERM):
        signal.signal(sig,lambda *args:(_ for _ in ()).throw(KeyboardInterrupt()))
    print('UniFi App Store · '+ucg.VERSION+' · instalación desde el gateway')
    print('Guarda una copia de UniFi. La instalación por consola puede afectar a la garantía.')
    print('No compartas en vídeo contraseñas, huellas privadas ni enlaces de autenticación.')
    print('Pulsa Intro para aceptar el valor entre corchetes.')
    with tempfile.TemporaryDirectory(prefix='.unifi-app-',dir='/data') as tmp:
        tempfile.tempdir=tmp
        ucg.CACHE=Path(tmp)/'downloads'
        wizard(args.installed)

if __name__=='__main__':
    try:main()
    except (EOFError,KeyboardInterrupt):sys.exit('\nInterrumpido. Vuelve al menú para comprobar el estado.')
    except sp.CalledProcessError:
        sys.exit('Operación interrumpida. Revisa el último mensaje. Si quedó una instalación, comprueba Estado o Reparar.')
    except (ValueError,OSError,RuntimeError,sp.SubprocessError,ucg.tarfile.TarError,getpass.GetPassWarning) as err:
        sys.exit('Asistente detenido · '+str(err))

