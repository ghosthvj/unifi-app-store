#!/usr/bin/env python3
"""Actualización estable de aplicaciones, independiente de UniFi OS y del instalador."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess as sp
import sys
import tarfile
import tempfile
import time
from dataclasses import dataclass

D=Path('/data/ucg-fiber')
C=D/'current'
sys.path.insert(0,str(Path(__file__).resolve().parent/'ui'))
from compat import PLATFORMS,check_binary
AGH_API='https://api.github.com/repos/AdguardTeam/AdGuardHome/releases/latest'
TS_BASE='https://pkgs.tailscale.com/stable/'
VERSION=r'(?:0|[1-9]\d{0,3})\.(?:0|[1-9]\d{0,3})\.(?:0|[1-9]\d{0,3})'
NAMES={'adguard':('AdGuardHome',),'tailscale':('tailscale','tailscaled')}
KEYS={'adguard':'AdGuard Home v','tailscale':'Tailscale '}

def require(ok,why):
    if not ok:raise ValueError(why)

def version(text):
    require(isinstance(text,str) and re.fullmatch(VERSION,text,re.ASCII),'Versión no estable o no reconocida')
    return tuple(map(int,text.split('.')))

def versions(body):
    items=body.strip().split(' · ')
    parsed={}
    for part in items:
        if part.startswith('Local '):
            match=re.fullmatch(r'Local ([a-z][a-z0-9_-]{0,40}) (.+)',part)
            require(match and 'local:'+match[1] not in parsed,'Servicio local no reconocido o repetido')
            version(match[2])
            parsed['local:'+match[1]]=match[2]
            continue
        for app,key in KEYS.items():
            if part.startswith(key):
                require(app not in parsed,'Versión repetida')
                value=part[len(key):]
                version(value)
                parsed[app]=value
    require(parsed,'Falta la versión de las aplicaciones')
    return parsed

def available(old,candidate):
    a,b=version(old),version(candidate)
    require(a[0]==b[0],'El cambio de versión principal requiere revisión manual')
    return b>a

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def validate_pin(text):
    require(isinstance(text,str) and re.fullmatch('[a-f0-9]{64}',text),'Falta una huella SHA-256 oficial válida')
    return text

def get(url,path=None,maximum=2*1024*1024):
    args=['curl','-q','-fsSL','--proto','=https','--proto-redir','=https','--noproxy','*',
          '--connect-timeout','10','--max-time','180' if path else '30','--retry','1',
          '--max-filesize',str(maximum),'--user-agent','UniFi-App-Store/1']
    if path:args+=['-o',str(path)]
    data=sp.check_output([*args,url],timeout=390 if path else 85,stderr=sp.DEVNULL)
    require(0<(path.stat().st_size if path else len(data))<=maximum,'Tamaño inesperado en una descarga')
    return data

@dataclass(frozen=True)
class Artifact:
    app:str
    release:str
    url:str
    pin:str
    members:dict

def metadata(app,arch):
    if app=='adguard':
        info=json.loads(get(AGH_API))
        tag=info['tag_name']
        require(tag.startswith('v') and info.get('prerelease') is False and info.get('draft') is False,
                'No hay una versión estable de AdGuard Home')
        ver=tag[1:]
        version(ver)
        filename=f'AdGuardHome_linux_{PLATFORMS[arch].agh_arch}.tar.gz'
        asset,=[x for x in info['assets'] if x['name']==filename]
        url=f'https://github.com/AdguardTeam/AdGuardHome/releases/download/{tag}/{filename}'
        require(asset.get('browser_download_url')==url and asset.get('state')=='uploaded',
                'El archivo no coincide con la publicación oficial de AdGuard Home')
        digest=asset.get('digest') or ''
        require(digest.startswith('sha256:'),'Falta la firma de integridad publicada por GitHub')
        return Artifact(app,ver,url,validate_pin(digest[7:]),{'AdGuardHome':'AdGuardHome/AdGuardHome'})
    require(app=='tailscale','Aplicación desconocida')
    info=json.loads(get(TS_BASE+'?mode=json'))
    ver=info['TarballsVersion']
    version(ver)
    require(int(ver.split('.')[1])%2==0,'No se admiten compilaciones de desarrollo de Tailscale')
    prefix=f'tailscale_{ver}_{arch}'
    require(info['Tarballs'][arch]==prefix+'.tgz','Archivo de Tailscale inesperado')
    url=TS_BASE+prefix+'.tgz'
    digest=get(url+'.sha256',maximum=1024).decode('ascii').strip()
    return Artifact(app,ver,url,validate_pin(digest),{m:prefix+'/'+m for m in NAMES[app]})

def unpack(artifact,arch,archive,out):
    require(sha(archive)==artifact.pin,'No coincide la huella de la descarga')
    with tarfile.open(archive,mode='r:gz') as package:
        members=package.getmembers()
        require(len(members)<512,'Archivo con demasiados elementos')
        for executable,source in artifact.members.items():
            options=[m for m in members if m.name.removeprefix('./')==source]
            require(len(options)==1 and options[0].isreg() and 52<=options[0].size<=128*1024**2,
                    'Entrada no reconocida en el paquete oficial')
            member=package.extractfile(options[0])
            header=member.read(64)
            check_binary(header,arch,executable)
            dest=out/executable
            with dest.open('xb') as f:
                f.write(header)
                shutil.copyfileobj(member,f,1024*1024)
            require(dest.stat().st_size==options[0].size,'Ejecutable incompleto')
            dest.chmod(0o700)

def inventory(base):
    items=[]
    for line in (base/'SHA256SUMS').read_text().splitlines():
        digest,sep,name=line.partition('  ')
        require(sep and re.fullmatch(r'[A-Za-z0-9_./-]+',name) and name not in items and
                not name.startswith('/') and '..' not in name.split('/'),'Referencia de archivo no válida')
        f=base/name
        require(f.resolve().is_relative_to(base.resolve()) and not f.is_symlink() and f.is_file() and
                sha(f)==validate_pin(digest),'Hay un archivo local alterado. Se cancela la actualización')
        items.append(name)
    require(all(x in items for x in ('manage','versions','architecture')),'Manifiesto incompleto')
    return items

def refresh_manifest(base,names):
    body=''.join(f'{sha(base/k)}  {k}\n' for k in names)
    tmp=base/'.SHA256SUMS.new'
    with tmp.open('x') as out:out.write(body)
    tmp.replace(base/'SHA256SUMS')

def menu_only(installed,target):
    """Only update administration files live. A daemon, unit or network change needs a restart."""
    old=set(inventory(installed))
    new=set(inventory(target))
    before=(installed/'versions').read_text()
    after=(target/'versions').read_text()
    if versions(before)!=versions(after):return False
    if versions(before).keys()-KEYS.keys():return False
    # Do not let a stale installer silently replace a later management program.
    prefix=r'^UniFi Gateway (\d+\.\d+\.\d+) · '
    a,b=(re.match(prefix,v) for v in (before,after))
    if not a or not b:return False
    previous,candidate=version(a[1]),version(b[1])
    if previous[:2]!=(1,4) or candidate[:2]!=(1,4) or candidate<previous:return False
    # The first delivery of the optional Tailscale DNS integration is inert.
    # Its activation is a separate, explicitly confirmed operation.
    optional={'tsdns.py','tsdns.service'}
    added=(previous < (1,4,2) <= candidate and
           set(versions(before))=={'adguard','tailscale'} and new-old==optional
           and not old-new and not old & optional and not (D/'tsdns.json').exists())
    if old!=new and not added:return False
    if previous >= (1,4,2) and set(versions(before))=={'adguard','tailscale'} and not optional<=old:
        return False
    if candidate >= (1,4,2) and set(versions(after))=={'adguard','tailscale'} and not optional<=new:
        return False
    management={'abrir','manage','updates.py','ts_options.py','versions','ui/gateway/manage',
                'ui/ucg.py','ui/instalar.py','ui/selector.py','ui/router.py','ui/profile_import.py','ui/compat.py'}
    required={'architecture','components','manage','versions','updates.service','on-boot','abrir'}
    for app in versions(before):
        required.update(NAMES[app])
        required.update({'ucg-helper','adguard.service','dns.service','panel.socket','panel.service','lan.py'}
                        if app=='adguard' else {'tailscale.service','ts_options.py'})
    if not required.issubset(old):return False
    return all(sha(installed/p)==sha(target/p) for p in old-management)

def retain_newer(installed,target):
    """Keep later vendor binaries when updating the installer from a pinned ZIP."""
    a=(installed/'versions').read_text()
    b=(target/'versions').read_text()
    declared=r'^UniFi Gateway (\d+\.\d+\.\d+) · '
    source,destination=(re.match(declared,v) for v in (a,b))
    if source and destination:
        require(version(destination[1])>=version(source[1]),
                'El instalador es anterior al instalado. Para volver atrás utiliza el menú de recuperación')
    old=versions(a)
    new=versions(b)
    require(old.keys()==new.keys(),'Las aplicaciones del paquete no coinciden')
    keep=[app for app in new if version(old[app])>version(new[app])]
    require(all(app in KEYS for app in keep),'No se puede bajar de versión un servicio local desde Actualizar')
    if not keep:return
    names=inventory(target)
    prior=inventory(installed)
    for app in keep:
        for name in NAMES[app]:
            require(name in prior and name in names,'Falta un binario verificado')
            shutil.copy2(installed/name,target/name)
        b=b.replace(KEYS[app]+new[app],KEYS[app]+old[app])
    (target/'versions').write_text(b)
    refresh_manifest(target,names)
    print('Se mantienen las versiones más recientes que ya estaban instaladas.')

def stage(current,changes,arch,target):
    names=inventory(current)
    excluded={name for artifact in changes for name in artifact.members}
    require(excluded.issubset(names),'La aplicación no pertenece a esta instalación')
    for name in names:
        if name in excluded:continue
        dst=target/name
        dst.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        shutil.copy2(current/name,dst)
    body=(target/'versions').read_text()
    old=versions(body)
    for artifact in changes:
        key=KEYS[artifact.app]
        require(available(old[artifact.app],artifact.release),'La actualización no es posterior')
        path=target/'incoming.tar.gz'
        get(artifact.url,path,96*1024**2)
        unpack(artifact,arch,path,target)
        path.unlink()
        body=body.replace(key+old[artifact.app],key+artifact.release)
        binary='AdGuardHome' if artifact.app=='adguard' else 'tailscale'
        out=sp.check_output([str(target/binary),'--version' if binary=='AdGuardHome' else 'version'],
                            stderr=sp.STDOUT,timeout=12,text=True)
        require(re.search(r'(?<![0-9.])'+re.escape(artifact.release)+r'(?![0-9.-])',out),
                'El binario no confirma la versión publicada')
    (target/'versions').write_text(body)
    refresh_manifest(target,names)
    if 'AdGuardHome' in excluded:
        with tempfile.TemporaryDirectory(dir=target) as test:
            yaml=Path(test)/'AdGuardHome.yaml'
            shutil.copy2(D/'agh/AdGuardHome.yaml',yaml)
            sp.run([str(target/'AdGuardHome'),'--check-config','-c',str(yaml),'-w',test],
                   check=True,stdout=sp.DEVNULL,stderr=sp.DEVNULL,timeout=45)

def record(ok,message):
    now=int(time.time())
    status={'time':now,'ok':ok,'summary':message}
    tmp=D/'.last-update.tmp'
    tmp.write_text(json.dumps(status))
    tmp.replace(D/'last-update.json')

def remaining(now,entry):
    if not isinstance(entry,dict):return 0
    when=entry.get('time')
    if type(when) is not int or when<0 or when>now or type(entry.get('ok')) is not bool:return 0
    return max(0,when+(86400 if entry['ok'] else 3600)-int(now))

def due(now,entry):
    return remaining(now,entry)==0

def last():
    if not (D/'last-update.json').exists():return {}
    try:
        data=json.loads((D/'last-update.json').read_text())
        if (isinstance(data,dict) and type(data.get('time')) is int and
            0<=data['time']<253402300800 and type(data.get('ok')) is bool):return data
    except (ValueError,OSError):pass
    return {}

def check(action):
    require(action in ('check','apply','daily'),'Acción desconocida')
    if action=='daily' and (not (D/'autoupdate').is_file() or not due(time.time(),last())):return
    require((D/'enabled').is_file() and not (D/'pending').exists() and not (D/'site-dns').exists(),
            'Hay trabajo pendiente o una integración local sin migrar')
    old=os.readlink(C)
    require(re.fullmatch(r'rel\.[A-Za-z0-9]+',old) and not (D/old).is_symlink(),'Versión activa incorrecta')
    here=D/old
    arch=(here/'architecture').read_text().strip()
    installed=versions((here/'versions').read_text())
    require(arch in PLATFORMS,'Arquitectura no admitida')
    inventory(here)
    changes=[]
    for app,prev in installed.items():
        if app.startswith('local:'):
            print(f'{app[6:]} · {prev} · se actualiza con el gestor',flush=True)
            continue
        art=metadata(app,arch)
        update=available(prev,art.release)
        print(f'{app} · local {prev} · estable {art.release} · '+('actualización disponible' if update else 'al día'),flush=True)
        if update:changes.append(art)
    if action=='check':return
    if changes:
        require(shutil.disk_usage(D).free>560*1024**2,'Falta espacio para conservar una copia de recuperación')
        with tempfile.TemporaryDirectory(prefix='.ucgf-update.',dir=D.parent) as tmp:
            stage(here,changes,arch,Path(tmp))
            require(os.readlink(C)==old,'La instalación cambió durante la descarga')
            if action=='daily':require((D/'autoupdate').is_file(),'Se ha desactivado la actualización diaria')
            sp.run(['./manage','update',old],cwd=tmp,check=True)
    record(True,','.join(f'{x.app} {x.release}' for x in changes) or 'al día')

if __name__=='__main__':
    os.umask(0o077)
    try:
        if sys.argv[1]=='retain':retain_newer(C,Path.cwd())
        elif sys.argv[1]=='menu-only':
            print('yes' if menu_only(C,Path.cwd()) else 'no')
        elif sys.argv[1]=='delay':
            delay=remaining(time.time(),last())
            print(min(900,delay) if delay>0 else 60)
        elif sys.argv[1]=='status':
            entry=last()
            if entry:
                print('Última comprobación ·',time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(entry['time'])),
                      '·',entry.get('summary','sin detalle'))
        else:check(sys.argv[1])
    except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,sp.SubprocessError,tarfile.TarError) as err:
        if sys.argv[1] in ('apply','daily') and D.is_dir():record(False,'revisar actualización')
        if isinstance(err,ValueError) and not isinstance(err,json.JSONDecodeError):
            sys.exit('Actualización detenida · '+str(err))
        sys.exit('Actualización detenida. Revisa la conectividad, el espacio y el estado del servicio.')
