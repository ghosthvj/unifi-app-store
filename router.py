#!/usr/bin/env python3
"""On-gateway menu. Uses the same checks as the SSH client."""
from __future__ import annotations
import argparse
import getpass
import hashlib
import ipaddress as ip
import json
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

def reopen_command():
    """Recommend the short command only if it resolves to our offline menu."""
    command=shutil.which('unifistore')
    if command:
        try:
            if Path(command).readlink()==OFFLINE:return 'unifistore'
        except OSError:
            pass
    return str(OFFLINE)

def select_admin(facts):
    """Select the gateway address, independent of the browser and DNS selection."""
    candidates=w.panel_access.available(facts)
    if not candidates:
        raise ValueError('No unique management LAN for the dashboard.')
    def priority(a):
        dev=facts.addresses[str(a)][0]
        return (dev!='br0',facts.zones[dev]!='UBIOS_LAN_LOCAL_USER',int(a.ip))
    return str(min(candidates,key=priority).ip)


def local_host(facts):
    if facts.existing and (D/'address').is_file():
        try:return str(ucg.lan((D/'address').read_text().strip()).ip)
        except (ValueError,OSError):pass  # A broken dashboard address must not lock out other apps.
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
    w.heading('Dashboard access' if new_password else 'AdGuard Home','' if new_password else 'DASHBOARD')
    w.detail('Dashboard',url,'accent')
    w.detail('Allowed from',w.panel_access.describe(src),'plain')
    if new_password is not None:
        w.detail('Username','admin')
        w.detail('Password',new_password)
        w.note('Save this password now. It appears only once.',tone='gold')
    else:
        w.note('Sign in with your saved credentials.',tone='muted')
    try:
        der=ssl.PEM_cert_to_DER_cert((D/'tls/cert.pem').read_text(encoding='ascii'))
        if not der:raise ValueError()
    except (OSError,ValueError):
        w.note('Cannot read certificate. Open Status and diagnostics before signing in.',tone='gold')
    else:
        print()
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
        after=run('doctor')
        w.ensure_link(before,after)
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
    return after

def reenable(facts,run):
    paused=D/'lan-paused.json'
    if paused.is_symlink():
        raise ValueError('Invalid saved DNS selection.')
    if paused.exists():
        if not paused.is_file() or paused.stat().st_size>16384:
            raise ValueError('Invalid saved DNS selection.')
        rows=json.loads(paused.read_bytes())
        w.validate_dns(rows)
        for row in rows:
            if (facts.addresses.get(row['addr'])!=[row['dev']] or
                    facts.zones.get(row['dev'])!=row['zone']):
                raise ValueError('A saved network changed. Check the gateway interfaces and zones.')
        scopes=[r['addr']+'='+r['src'] for r in rows]
        if 'target' in rows[0]:
            if rows[0]['addr']!=(D/'address').read_text().strip():
                raise ValueError('The shared DNS listener changed. Check the gateway address.')
            scopes.insert(0,'--shared-listener')
        w.note('Resume filtering for the last selected devices or networks.')
    else:
        scopes=initial_dns_scopes()
        if not scopes:return
    ucg.execute([],'lan-preview',scopes)
    if w.actions('Enable',safe_default=True):
        apply_dns(scopes,facts,run)
        w.show_dhcp([],scopes)

def initial_dns_scopes():
    """Choose from configured sources if an older manager discarded the selection."""
    endpoints=[ucg.lan((D/'address').read_text().strip())]
    if (D/'extra-lans').exists():
        endpoints.extend(ucg.lan(line) for line in (D/'extra-lans').read_text().split())
    ucg.validate_lans(endpoints)
    admitted=[]
    if (D/'allowed-dns').exists():
        admitted=[ip.IPv4Network(raw) for raw in (D/'allowed-dns').read_text().split()]
    scopes=[]
    for net in endpoints:
        matches=[n for n in admitted if n.subnet_of(net.network)] if admitted else [net.network]
        if not matches and net==endpoints[0]:continue
        if len(matches)!=1:
            raise ValueError('Multiple exceptions or a missing network source. Check the scopes with lan-preview.')
        scopes.append(str(net)+'='+ucg.source(str(matches[0]),net))
    if not scopes:raise ValueError('No configured DNS sources')
    if len(scopes)>1:
        w.note('No previous selection saved. Choose which networks should use AdGuard.')
        chosen=w.selector.network_picker([v.split('=')[1] for v in scopes],w.ink,initial=[])
        if not chosen:return
        scopes=[scopes[i] for i in chosen]
    if scopes[0].startswith(str(endpoints[0])+'='):scopes.insert(0,'--shared-listener')
    return scopes

def edit_dns():
    """Only offer networks already authorized by the AdGuard configuration."""
    raw=(D/'lan.json').read_bytes()
    rows=json.loads(raw)
    w.validate_dns(rows)
    primary=ucg.lan((D/'address').read_text().strip())
    nets=[primary]
    if (D/'extra-lans').exists():
        nets.extend(ucg.lan(a) for a in (D/'extra-lans').read_text().split())
    ucg.validate_lans(nets)
    admitted=[str(a.network) for a in nets]
    if (D/'allowed-dns').exists():
        admitted=(D/'allowed-dns').read_text().split()
    entries=[f'{a}={n}' for a in nets for n in admitted if ip.IPv4Network(n).subnet_of(a.network)]
    current=[r['addr']+'='+r['src'] for r in rows]
    if not set(current)<=set(entries) or len({e.split('=')[0] for e in entries})!=len(entries):
        raise ValueError('Custom DNS sources detected. Check the original configuration.')
    w.heading('AdGuard Home','LOCAL DNS')
    w.note('Choose which devices or networks use AdGuard on port 53.')
    chosen=w.selector.network_picker([v.split('=')[1] for v in entries],w.ink,
                                     initial=[entries.index(v) for v in current])
    if chosen is None:return
    scopes=[entries[i] for i in chosen]
    w.next_page()
    w.heading('AdGuard Home','LOCAL DNS')
    if set(current)==set(scopes):
        w.note('No DNS changes.')
        w.show_dhcp([],scopes)
        return
    if 'target' in rows[0]:
        if not scopes[0].startswith(str(primary)+'='):
            raise ValueError('This older shared listener requires the management network.')
        scopes.insert(0,'--shared-listener')
    w.detail('AdGuard',', '.join(entries[i].split('=')[1] for i in chosen))
    bypass=[v.split('=')[1] for i,v in enumerate(entries) if i not in chosen]
    if bypass:w.detail('UniFi DNS',', '.join(bypass))
    w.note('Local DNS may briefly use UniFi. Dashboard access and DHCP stay unchanged.',tone='gold')
    if w.actions('Apply',safe_default=True):
        ucg.execute([],'edit-dns',(hashlib.sha256(raw).hexdigest(),*scopes))
        w.note('Local DNS networks updated.',tone='green')
        w.show_dhcp([],scopes)


def maintenance(run,facts,host,installed):
    dns_setup=None
    manager=D/'current/manage'
    commands=manager.read_text() if manager.is_file() else ''
    facts.remove_one='remove-app) lock;' in commands and (D/'enabled').is_file()
    facts.dns_rules=any((D/name).is_file() for name in ('scope','lan.json'))
    facts.legacy_filter=(D/'tsdns.json').is_file()
    # A downloaded menu still calls the installed manager for DNS changes.
    facts.legacy_dns_pair=facts.legacy_filter and 'check_local_dns()' not in commands
    facts.edit_dns=('edit-dns) lock;' in commands and (D/'lan.json').is_file() and (D/'enabled').is_file())
    if facts.edit_dns:dns_setup=edit_dns
    if (w.REGISTRY.has(facts.apps,'adguard') and (D/'address').is_file() and (D/'current/lan.py').is_file()
            and not (D/'scope').exists() and not (D/'lan.json').exists()):
        dns_setup=lambda:reenable(facts,run)
    result=w.maintenance([],run,facts,host,offline=installed,dns_setup=dns_setup)
    if result in ('exit','removed','purged') or w.addition_key(result,facts):return result
    return 'again'


@ucg.interactive(brief=True)
def wizard(installed=False,add=False,new=None,*,restart_files=None):
    exists=D.exists() or D.is_symlink()
    if (installed or add) and not exists:raise ValueError('Saved installation missing.')
    if new is not None and (exists or new not in w.REGISTRY.keys):
        raise ValueError('Cannot start a fresh setup. Reopen the catalog.')
    apps='both'
    if not exists:
        apps=w.REGISTRY.encode((new,)) if new is not None else w.catalog()
        if apps is None:return
    facts=ucg.execute([],'doctor',(apps,),data=ucg.manager_source())
    w.show_platform(facts)
    if exists!=facts.existing:raise ValueError('Local state changed. Run diagnostics again.')
    if facts.existing:apps=facts.apps
    def run(*args):
        if args==('status',):return w.wizard_status([])
        if args==('panel-info',):return panel_details()
        if args[0]=='purge' and restart_files is not None:
            restart_files.update(verified_menu_files())
        return ucg.main(['--host',host,'--apps',apps,*args],connection=[])
    adding=facts.existing
    if adding:
        host=local_host(facts)
        if not add:
            result=maintenance(run,facts,host,installed)
            apps=w.addition_key(result,facts)
            if not apps:return result
        elif add is True:
            apps=w.choose_addition(facts)
            if apps is None:return
        else:
            apps=w.addition_key('add:'+add,facts)
        # Older updaters only staged templates known to the previous catalog.
        # A first addition from the matching release fills in any missing ones.
        if installed and not all((ucg.ROOT/'gateway'/name).is_file()
                                 for key in w.NETWORK_APPS for name in ucg.APP_TEMPLATES[key]):
            w.note('Downloading the matching setup files for this gateway upgrade.')
            return sp.run(['bash',str(ucg.ROOT/'install.sh'),'--add',apps],check=True)
        w.note('Existing apps keep their settings and update schedule.')
    if w.REGISTRY.has(apps,'adguard'):
        host=select_admin(facts)
    else:
        host=local_host(facts)
    plan=w.configure(apps,facts,host,ssh=[])
    if plan is None:return 'again'
    opts,scopes=plan.options,plan.scopes
    run('plan',*opts)
    if not plan.summary(updates=not adding,ssh=[]):
        print('Canceled before installation.')
        return 'again'
    w.stage(1,'Check '+w.REGISTRY.labels[apps]+' compatibility' if apps in w.NETWORK_APPS else 'Download, verify and test in isolation')
    if w.REGISTRY.has(apps,'tailscale'):
        print('The netfilter=off message is expected. UniFi manages the firewall.',flush=True)
    if apps not in w.NETWORK_APPS:
        run('trial',*plan.local_options,*(['--repeat'] if adding else []))
    password=secrets.token_urlsafe(21) if w.REGISTRY.has(apps,'adguard') else None
    installed_here=False
    try:
        w.stage(2,'Install and verify services')
        if password:ucg.generated_password=password
        run('add' if adding else 'install',*opts)
        installed_here=True
        ucg.generated_password=None
        if not adding:w.wizard_status([],preparing=True)
        after=run('doctor')
        w.ensure_link(facts,after)
        w.stage(3,'Network settings')
        if scopes:
            w.heading('AdGuard Home','DNS CHECK')
            after=apply_dns(scopes,facts,run)
        if w.REGISTRY.has(apps,'tailscale'):
            plan.link(run,facts)
            w.ensure_link(facts,run('doctor'))
            if not (plan.link_name and w.selector.reserved_rows):
                try:info=run('ts-info')
                except (OSError,ValueError,sp.SubprocessError):
                    print('Tailscale status unconfirmed. Open Status and diagnostics to check.')
                else:w.ts_summary(info)
        if password:
            w.next_page()
            w.heading('AdGuard Home','INSTALLED')
            if 'unknown' in after.link[:2]:
                w.note('Cloud connection unconfirmed. Check https://unifi.ui.com/',tone='gold')
            if scopes:
                w.detail('DNS filtering',', '.join(scope.split('=')[-1] for scope in scopes))
                w.show_dhcp([],scopes)
            else:
                w.note('Local DNS only. Client DNS is unchanged.',tone='muted')
        elif 'stopliga' in plan.steps:
            plan.steps['stopliga'].finish([])
        elif 'movistar' in plan.steps:
            w.next_page()
            w.heading('Movistar Triple VLAN','CONFIGURED')
            plan.steps['movistar'].show()
        else:
            w.note('Installation complete on the gateway.',tone='green')
        return 'again'
    finally:
        ucg.generated_password=None
        if (D/'enabled').is_file():
            if password:panel_details(password if installed_here else None)
            print()
            w.note('Reopen with '+reopen_command(),tone='muted')

def installed_paths():
    # Rollback removes the release that launched this menu. Stay in the
    # persistent parent and follow the current link for the final diagnosis.
    os.chdir(D)
    ucg.GATEWAY=D/'current'

def verified_menu_files():
    """Keep the current catalog in memory only for a confirmed last-app removal."""
    release=ucg.ROOT.parent
    manifest=release/'SHA256SUMS'
    if not manifest.is_file() or manifest.is_symlink():
        raise ValueError('Missing menu checksums. Reopen the installer.')
    pins={name:digest for digest,name in (line.split('  ',1) for line in manifest.read_text().splitlines())}
    if 'ui/gateway/tailscale.service' in pins:
        sources={name:'ui/'+name for name in ucg.menu_files()}
        for name in (*ucg.CORE_FILES,'open'):
            sources['gateway/'+name]=name
    else:
        # Legacy releases only carried a verified bootstrap script.
        sources={'install.sh':'ui/install.sh'}
    saved={}
    for dest,name in sources.items():
        path=release/name
        if name not in pins or path.resolve()!=path or not path.is_file():
            raise ValueError('Setup files changed. Reopen the installer.')
        body=path.read_bytes()
        if hashlib.sha256(body).hexdigest()!=pins[name]:
            raise ValueError('Unverified setup file. Reopen the installer.')
        saved[dest]=body
    return saved


def detached_catalog(files):
    """Offer the same catalog after removing the last app."""
    os.chdir(D.parent)
    while True:
        key=w.catalog()
        if key is None:return
        if D.exists() or D.is_symlink():
            raise ValueError('Installation changed. Reopen the catalog.')
        with tempfile.TemporaryDirectory() as tmp:
            for name,body in files.items():
                path=Path(tmp)/name
                path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                path.write_bytes(body)
            if 'router.py' in files:
                cmd=[sys.executable,'-EsB',str(Path(tmp)/'router.py')]
            else:
                w.note('Downloading the matching installer from GitHub…')
                cmd=['bash',str(Path(tmp)/'install.sh')]
            result=sp.run([*cmd,'--new',key])
        if not result.returncode:return
        if result.returncode<0 or D.exists() or D.is_symlink():result.check_returncode()
        w.next_page()
        w.note('Setup stopped. Check internet access and try again, or press q to quit.',tone='gold')


def session(installed,add,new=None):
    restart_files={} if installed else None
    while True:
        release=(D/'current').resolve()
        result=wizard(installed,add,new,restart_files=restart_files)
        add,new=False,None
        if not w.return_to_catalog(result):return
        if result=='purged':
            if D.exists() or D.is_symlink():
                raise ValueError('Installation still present. Reopen the catalog to check its status.')
            w.next_page()
            w.note('All apps and the manager were removed.',tone='green')
            if installed:return detached_catalog(restart_files)
            continue
        if installed and release!=(D/'current').resolve():
            return 'reload'
        w.next_page()


def main():
    parser=argparse.ArgumentParser(description='UniFi App Store on the gateway')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--installed',action='store_true')
    mode.add_argument('--add',nargs='?',const=True,default=False)
    mode.add_argument('--new',choices=w.REGISTRY.keys)
    args=parser.parse_args()
    if os.geteuid()!=0 or sys.platform!='linux' or not Path('/run/systemd/system').is_dir() or not Path('/data').is_dir():
        raise ValueError('Run this menu as an administrator on the UniFi gateway.')
    os.umask(0o077)
    if args.installed:installed_paths()
    warnings.simplefilter('error',getpass.GetPassWarning)
    for sig in (signal.SIGHUP,signal.SIGTERM):
        signal.signal(sig,lambda *args:(_ for _ in ()).throw(KeyboardInterrupt()))
    with w.screen():
        w.brand('ON THE GATEWAY',args.installed)
        with tempfile.TemporaryDirectory(prefix='.unifi-app-',dir='/data') as tmp:
            tempfile.tempdir=tmp
            ucg.CACHE=Path(tmp)/'downloads'
            result=session(args.installed,args.add,args.new)
    if result=='reload':
        os.execv('/bin/bash',['bash',str(OFFLINE)])

if __name__=='__main__':
    try:main()
    except (EOFError,KeyboardInterrupt):sys.exit('\nInterrupted. Reopen the menu to check status.')
    except sp.CalledProcessError:
        sys.exit('Operation interrupted. Check the last message. If installation started, check Status or Repair.')
    except (ValueError,OSError,RuntimeError,sp.SubprocessError,ucg.tarfile.TarError,getpass.GetPassWarning) as err:
        sys.exit(w.ink('Setup stopped · '+str(err),'error',stream=sys.stderr))
