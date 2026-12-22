#!/usr/bin/env python3
"""On-gateway menu. Uses the same checks as the SSH client."""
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

import wizard as w
import ucg
from gateway.lan import probe

D=Path('/data/ucg-fiber')
OFFLINE=D/'current'/'open'

def select_admin(facts):
    """Debug has no reliable IP of the browser. Do not silently use the whole subnet."""
    guest='UBIOS_GUEST_LOCAL_USER'
    if not any(facts.zones[facts.addresses[str(a)][0]]!=guest for a in w.eligible_lans(facts)):
        raise ValueError('No unique management LAN for the dashboard. Check UniFi interfaces and zones.')
    proposed=facts.peer
    while True:
        raw=proposed or w.ask('Local IP of the computer that will access the AdGuard dashboard')
        try:
            client=ip.IPv4Address(raw)
            choices=[ucg.lan(k) for k in facts.addresses if client in ucg.lan(k).network]
            if len(choices)!=1:raise ValueError()
            addr=choices[0]
            ucg.source(raw,addr)
            host=str(addr.ip)
            w.networks(facts,host)
        except ValueError:
            w.note('Choose a device on a management LAN detected by the gateway.',tone='gold')
            proposed=''
            continue
        if facts.zones[facts.addresses[str(addr)][0]]==guest:
            msg='Guest devices cannot access the dashboard. Choose a management IP.'
            if proposed:raise ValueError(msg)
            w.note(msg,tone='gold')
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
    raise ValueError('Could not identify a local IPv4 LAN on this gateway.')

def panel_details(new_password=None):
    if not (D/'panel.conf').is_file():return
    address,src=(D/'panel.conf').read_text().split()
    port=ucg.port((D/'ports.conf').read_text().split()[2])
    url=f'https://{ucg.lan(address).ip}:{port}/'
    w.heading('AdGuard Home','DASHBOARD ACCESS')
    w.detail('Dashboard',url,'accent')
    w.note('Access allowed from '+w.panel_access.describe(src))
    if new_password is not None:
        w.detail('Username','admin')
        w.detail('Password',new_password)
        w.note('Save this in a password manager now. Keep this screen private and off camera.',tone='gold')
    else:
        w.note('Existing username and password kept.')
    try:
        der=ssl.PEM_cert_to_DER_cert((D/'tls/cert.pem').read_text(encoding='ascii'))
        if not der:raise ValueError()
    except (OSError,ValueError):
        w.note('Cannot read certificate. Open Status and diagnostics before signing in.',tone='gold')
    else:
        w.note('Certificate SHA-256 fingerprint',tone='muted')
        print('  '+hashlib.sha256(der).hexdigest().upper())
        w.note('Compare it with the browser fingerprint before signing in.',tone='muted')

def apply_dns(scopes,before,run):
    ucg.execute([],'lan-preview',scopes)
    ucg.execute([],'lan-on',scopes)
    try:
        port=ucg.port((D/'ports.conf').read_text().split()[0])
        for tcp in (False,True):probe('127.0.0.1',port,tcp)
        for domain in ('example.org','unifi.ui.com'):w.check_domain('127.0.0.1',domain,port)
        w.ensure_link(before,run('doctor'))
    except BaseException:
        w.note('Local DNS verification failed. Removing the new rules.',tone='error')
        ucg.execute([],'dns-off')
        print('AdGuard is still installed. Check the upstream DNS servers on the dashboard, then choose Enable DNS for configured networks.')
        raise
    w.note('Service and local rules passed all checks.',tone='green')
    print('Test port 53 from each selected LAN.')
    for entry in scopes:
        if '=' not in entry:continue
        gateway,origin=entry.split('=')
        print(f'  {origin} → {gateway.split("/")[0]}')
    w.note('DHCP stays unchanged. In single-device mode, all other clients keep native DNS.')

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
            raise ValueError('Multiple exceptions or a missing network source. Check the scopes with lan-preview.')
        scopes.append(str(net)+'='+ucg.source(str(matches[0]),net))
    ucg.execute([],'lan-preview',scopes)
    if w.ask('Type ENABLE to activate these sources and ports')=='ENABLE':
        apply_dns(scopes,facts,run)

def maintenance(run,facts,host,installed):
    dns_setup=None
    if (w.REGISTRY.has(facts.apps,'adguard') and (D/'address').is_file() and (D/'current/lan.py').is_file()
            and not (D/'scope').exists() and not (D/'lan.json').exists()):
        dns_setup=lambda:reenable(facts,run)
    if w.maintenance([],run,facts,host,offline=installed,dns_setup=dns_setup)=='add':return 'add'
    if (D/'enabled').is_file() and (D/'current/open').is_file():
        if w.REGISTRY.has(facts.apps,'adguard'):panel_details()
        w.note('To reopen the menu, run '+str(OFFLINE),tone='accent')

@ucg.interactive(brief=True)
def wizard(installed=False,add=False):
    exists=D.exists() or D.is_symlink()
    if (installed or add) and not exists:raise ValueError('Saved installation missing.')
    apps='both'
    if not exists:
        apps=w.catalog()
        if apps is None:return
    facts=ucg.execute([],'doctor',(apps,),data=ucg.manager_source())
    if exists!=facts.existing:raise ValueError('Local state changed. Run diagnostics again.')
    if facts.existing:apps=facts.apps
    def run(*args):
        if args==('status',):return w.wizard_status([])
        return ucg.main(['--host',host,'--apps',apps,*args],connection=[])
    adding=facts.existing
    if adding:
        host=local_host(facts)
        if not add and maintenance(run,facts,host,installed)!='add':return
        if installed:
            w.note('Downloading the matching installer from GitHub. You will review the app before installation.')
            return sp.run(['bash',str(D/'current/ui/install.sh'),'--add'],check=True)
        apps=w.choose_addition(facts)
        if apps is None:return
        w.note('Keeping '+w.REGISTRY.label(facts.apps)+' and its settings. The update schedule stays unchanged.')
    first_heading=False
    if not w.REGISTRY.has(apps,'adguard'):
        host=local_host(facts)
    else:
        if not facts.peer:
            first_heading=True
            w.app_heading(apps,'adguard')
            w.note('Check the network settings on your computer for its IP.',tone='muted')
        host=select_admin(facts)
    plan=w.configure(apps,facts,host,first_heading=first_heading)
    if plan is None:return
    opts,scopes=plan.options,plan.scopes
    run('plan',*opts)
    if not plan.summary(updates=not adding):
        print('Canceled before installation.')
        return
    w.stage(1,'Download, verify and test in isolation')
    if w.REGISTRY.has(apps,'tailscale'):
        print('The netfilter=off message is expected. UniFi manages the firewall.',flush=True)
    run('trial',*plan.local_options,*(['--repeat'] if adding else []))
    password=secrets.token_urlsafe(21) if w.REGISTRY.has(apps,'adguard') else None
    installed_here=False
    try:
        w.stage(2,'Install and verify services')
        if password:ucg.generated_password=password
        run('add' if adding else 'install',*opts)
        installed_here=True
        ucg.generated_password=None
        w.wizard_status([],preparing=True)
        w.ensure_link(facts,run('doctor'))
        w.stage(3,'Updates and network settings')
        if not adding and w.vendor_updates(apps):run('updates-on')
        if scopes:
            w.heading('AdGuard Home','DNS CHECK')
            apply_dns(scopes,facts,run)
        if w.REGISTRY.has(apps,'tailscale'):
            plan.link(run,facts)
            w.ensure_link(facts,run('doctor'))
            try:info=run('ts-info')
            except (OSError,ValueError,sp.SubprocessError):
                print('Tailscale status unconfirmed. Open Status and diagnostics to check.')
            else:w.ts_summary(info)
        print()
        w.note('Installation complete on the gateway.',tone='green')
    finally:
        ucg.generated_password=None
        if (D/'enabled').is_file():
            if password:panel_details(password if installed_here else None)
            w.note('To reopen the menu, run '+str(OFFLINE),tone='accent')

def installed_paths():
    # Rollback removes the release that launched this menu. Stay in the
    # persistent parent and follow the current link for the final diagnosis.
    os.chdir(D)
    ucg.GATEWAY=D/'current'

def main():
    parser=argparse.ArgumentParser(description='UniFi App Store on the gateway')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--installed',action='store_true')
    mode.add_argument('--add',action='store_true')
    args=parser.parse_args()
    if os.geteuid()!=0 or sys.platform!='linux' or not Path('/run/systemd/system').is_dir() or not Path('/data').is_dir():
        raise ValueError('Run this menu as an administrator on the UniFi gateway.')
    os.umask(0o077)
    if args.installed:installed_paths()
    warnings.simplefilter('error',getpass.GetPassWarning)
    for sig in (signal.SIGHUP,signal.SIGTERM):
        signal.signal(sig,lambda *args:(_ for _ in ()).throw(KeyboardInterrupt()))
    w.brand('ON THE GATEWAY',args.installed)
    with tempfile.TemporaryDirectory(prefix='.unifi-app-',dir='/data') as tmp:
        tempfile.tempdir=tmp
        ucg.CACHE=Path(tmp)/'downloads'
        wizard(args.installed,args.add)

if __name__=='__main__':
    try:main()
    except (EOFError,KeyboardInterrupt):sys.exit('\nInterrupted. Reopen the menu to check status.')
    except sp.CalledProcessError:
        sys.exit('Operation interrupted. Check the last message. If installation started, check Status or Repair.')
    except (ValueError,OSError,RuntimeError,sp.SubprocessError,ucg.tarfile.TarError,getpass.GetPassWarning) as err:
        sys.exit(w.ink('Setup stopped · '+str(err),'error',stream=sys.stderr))
