"""Publica solo versiones estables que superaron las pruebas del repositorio privado."""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess as sp
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import verificar as check

ORIGIN = 'https://unifi.jonatancastro.com'
REPO = 'jcastro/unifi-app-store'
LIMIT = 25 * 1024**2
# Los documentos internos, el código de distribución y las herramientas del propietario quedan fuera.
FILES = """
instalar-router.sh instalar.py selector.py router.py compat.py ucg.py panel_access.py profile_import.py
gateway/abrir gateway/updates.py gateway/updates.service gateway/manage gateway/local.service
gateway/__init__.py gateway/adguard.service gateway/dns.service gateway/tailscale.service gateway/panel.service
gateway/panel.socket gateway/on-boot gateway/exercise gateway/lan.py gateway/ts_options.py gateway/tsdns.py
gateway/tsdns.service helper/LICENSE-Go helper/ucg-amd64 helper/ucg-arm helper/ucg-arm64
""".split()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def number(tag):
    if not isinstance(tag, str) or not re.fullmatch('v'+check.NUMBER, tag):
        return ()
    values = tuple(map(int, tag[1:].split('.')))
    return values if max(values) < 10**7 else ()


def select(releases, trial=''):
    if trial:
        require(number(trial), 'Indica la etiqueta de ensayo, por ejemplo v1.4.11')
    ready = [r for r in releases if r.get('draft') is False and number(r.get('tag_name'))
             and (r['tag_name'] == trial if trial else r.get('prerelease') is False)]
    if not ready:
        require(not trial, 'La versión de ensayo no existe o es un borrador')
        return None
    return max(ready, key=lambda r:number(r['tag_name']))


def rest(endpoint, pages=False):
    args = ['gh','api','repos/'+REPO+endpoint]
    if pages:
        args += ['--paginate','--slurp']
    result = json.loads(sp.check_output(args, timeout=100))
    return [r for page in result for r in page] if pages else result


def eligible(release):
    tag = release['tag_name']
    sha = rest('/commits/'+tag)['sha']
    require(re.fullmatch('[a-f0-9]{40}',sha),'Commit no válido')
    runs = rest('/actions/workflows/pruebas.yml/runs?event=release&head_sha='+sha+'&per_page=100')['workflow_runs']
    candidates = [r for r in runs if r['event']=='release' and r['head_branch']==tag and r['head_sha']==sha]
    require(candidates and candidates[0]['conclusion']=='success','Faltan pruebas correctas de la publicación '+tag)
    when = candidates[0]['updated_at']
    require(all(a['updated_at'] <= when for a in release['assets']),'Los adjuntos cambiaron después de las pruebas')
    print('Pruebas verificadas',tag,candidates[0]['html_url'],flush=True)


def minimal(archive, tag):
    require(number(tag),'Etiqueta no válida')
    base = 'UniFi-App-Store-'+tag[1:]+'/'
    with zipfile.ZipFile(io.BytesIO(archive)) as source:
        names = source.namelist()
        require(len(names)==len(set(names)), 'ZIP con nombres repetidos')
        members = FILES + sorted(n[len(base):] for n in names
                                 if n.startswith(base) and re.fullmatch(r'apps/[a-z][a-z0-9_]{0,40}\.py',n[len(base):]))
        parts = {}
        for name in members:
            info = source.getinfo(base+name)
            require(info.file_size<=12*1024**2 and stat.S_ISREG(info.external_attr>>16),'Elemento inesperado')
            parts[name] = source.read(info)
        require(('VERSION = "'+tag[1:]+'"').encode() in parts['ucg.py'].splitlines(),'Versión interna incorrecta')
        manifest = b''.join((hashlib.sha256(data).hexdigest()+'  '+name+'\n').encode()
                            for name,data in parts.items())
        original = set(source.read(base+'SHA256SUMS').splitlines())
        require(set(manifest.splitlines())<=original,'El manifiesto no coincide')
        parts['SHA256SUMS'] = manifest
    output = io.BytesIO()
    with zipfile.ZipFile(output,'w') as package:
        for name,data in parts.items():
            entry = zipfile.ZipInfo(base+name,(2026,1,1,0,0,0))
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o600)<<16
            package.writestr(entry,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=8)
    require(0 < output.tell() <= LIMIT, 'Paquete demasiado grande')
    return output.getvalue()


def same_release(one, two):
    """Descargar un adjunto cambia su contador aunque su contenido sea idéntico."""
    def identity(r):
        keys = ('id','tag_name','draft','prerelease','target_commitish','body')
        files = sorted((a['id'],a['name'],a['size'],a['state'],a['digest'],a['updated_at']) for a in r['assets'])
        return [r[k] for k in keys],files
    return bool(one and two and identity(one)==identity(two))


def bundle(release):
    import tempfile
    tag = release['tag_name']
    name = 'UniFi-App-Store-'+tag[1:]
    with tempfile.TemporaryDirectory() as temp:
        target = Path(temp)
        def api(path,binary):
            if binary:
                return check.api(path,True)
            current = rest(path)
            require(same_release(current,release), 'La publicación ha cambiado durante la verificación')
            return json.dumps(current)
        check.download(tag,name,target,api)
        data = (target/(name+'.zip')).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        require((target/(name+'.zip.sha256')).read_text().strip()==digest+'  '+name+'.zip','Suma incorrecta')
        require(digest in release['body'],'La huella no aparece en las notas verificadas')
        return minimal(data,tag)


class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def oidc(path):
    endpoint = os.environ['ACTIONS_ID_TOKEN_REQUEST_URL']+'&audience='+urllib.parse.quote(ORIGIN+path,safe='')
    req = urllib.request.Request(endpoint,headers={'Authorization':'Bearer '+os.environ['ACTIONS_ID_TOKEN_REQUEST_TOKEN']})
    with urllib.request.build_opener(Direct).open(req, timeout=20) as r:
        token = json.load(r)['value']
    require(re.fullmatch(r'[\w-]+\.[\w-]+\.[\w-]+',token),'Identidad no válida')
    print('::add-mask::'+token, flush=True)
    return token


def call(path, token='', method='GET', data=None, limit=50000):
    req = urllib.request.Request(ORIGIN+path,method=method,data=data,
                                 headers={'User-Agent':'UniFi-App-Store-Publisher/1.0 (+https://unifi.jonatancastro.com/)'})
    if token:
        req.add_header('Authorization','Bearer '+token)
    if data:
        req.add_header('Content-Type','application/zip')
    with urllib.request.build_opener(Direct).open(req,timeout=60) as res:
        body = res.read(limit+1)
        require(res.status==200 and len(body)<=limit,'Respuesta inesperada')
        return body


def unavailable(path):
    try:
        call(path,limit=LIMIT)
    except urllib.error.HTTPError as error:
        if error.code==404:
            return
        raise
    raise ValueError('Descarga prematura desde la URL pública')


def public_command(current):
    # El publicador usa el mismo cliente HTTPS que el descargador.
    body = call('/')
    ok = b'--comprobar' in body if current else b'No se ha instalado nada' in body
    print('Estado del enlace desde GitHub', 'correcto' if ok else 'inesperado',flush=True)
    return ok


def rendered(prefix,private):
    template = (HERE.parent/'canal'/'inicio.sh').read_text(encoding='utf-8')
    version,digest = prefix.split('/')[-2:]
    header = "headers['Authorization'] = 'Bearer ' + os.environ['UNIFI_ENSAYO']" if private else ''
    return (template.replace('@VERSION@',version).replace('@DIGEST@',digest)
            .replace('@URL@',ORIGIN+prefix+'/app.zip').replace('@AUTH@',header)).encode()


def exercise(script,prefix,token=''):
    known = rendered(prefix,bool(token))
    print('Lanzador recibido',len(script),hashlib.sha256(script).hexdigest(),flush=True)
    require(script==known,'El lanzador no coincide con el validado en main. Revisa la versión del Worker.')
    # No se heredan las credenciales de GitHub ni las del proceso que publica.
    env = dict(PATH='/usr/bin:/bin',LANG='C.UTF-8',NO_COLOR='1',TERM='dumb',UNIFI_ENSAYO=token)
    proc = sp.run(['bash','-s','--','--comprobar'],input=script,capture_output=True,env=env,timeout=185)
    text = proc.stdout.decode('utf-8',errors='replace')
    if proc.returncode:
        print('Código del lanzador',proc.returncode, 'HTTP',re.findall(rb'HTTP (\d{3})',proc.stderr))
    require(proc.returncode==0 and all(s in text for s in ('AdGuard Home','Tailscale','Aplicación 1 de 2',
            'Aplicación 2 de 2','En el router empezarían','No se han hecho cambios')), 'Falló el recorrido del instalador')
    print('Descarga, SHA-256, archivos internos y asistente de ambas aplicaciones correctos',flush=True)


def read_current():
    meta = json.loads(call('/version.json'))
    require('estable' in meta, 'Respuesta de versión no válida')
    return meta['estable']


def deliver(release,trial):
    tag = release['tag_name']
    require(trial==tag if trial else release['prerelease'] is False,'Se intentó publicar una versión de prueba')
    require(release['draft'] is False and number(tag),'Borrador o etiqueta no válida')
    eligible(release)
    current = read_current()
    visible = public_command(current)
    require(visible,'La consola externa no recibió el lanzador esperado')
    if current and not trial:
        if current['version']==tag[1:]:
            print('La estable ya está publicada',tag)
            return
        require(number(tag)>number('v'+current['version']),'No se permite retroceder de versión')
    data = bundle(release)
    digest = hashlib.sha256(data).hexdigest()
    prefix = ('/ensayo/' if trial else '/estable/')+tag[1:]+'/'+digest
    path = prefix+'/app.zip'
    print('Preparando',tag,'ensayo privado' if trial else 'estable',len(data),'bytes',digest,flush=True)
    token = oidc(prefix)
    require(call(path,token,'PUT',data)==b'OK','Carga rechazada')
    unavailable(path)
    print('Acceso anónimo al archivo preparado bloqueado',flush=True)
    # KV puede necesitar tiempo para reflejar una escritura.
    for attempt in range(8):
        try:
            require(call(path,token,limit=LIMIT)==data,'El ZIP recibido difiere del enviado')
            break
        except urllib.error.HTTPError as e:
            if e.code!=404 or attempt==7:raise
            time.sleep(10)
    exercise(call(prefix+'/inicio.sh', token),prefix,token)
    if trial:
        unavailable(prefix+'/inicio.sh')
        unavailable(path)
        require(read_current()==current,'Se ha modificado la versión pública durante el ensayo')
        print('Ensayo privado correcto · Sin cambio de versión pública · Caducidad de 15 minutos')
        return
    require(same_release(select(rest('/releases?per_page=100',True)),release),'Ha cambiado la selección estable')
    eligible(release)
    require(call(prefix+'/activar',token,'POST',b'')==b'OK','No se confirmó la publicación')
    for _ in range(10):
        if read_current()==dict(version=tag[1:],sha=digest):
            exercise(call('/'),prefix)
            print('Versión pública verificada',tag)
            return
        time.sleep(8)
    raise ValueError('Pendiente comprobar la propagación de la estable')


def main():
    require(os.environ.get('GITHUB_REPOSITORY')==REPO and os.environ.get('GITHUB_REF')=='refs/heads/main',
            'Solo desde main del repositorio original')
    trial = os.environ.get('ENSAYO','')
    target = select(rest('/releases?per_page=100',True),trial)
    if not target:
        require(read_current() is None,'La versión publicada ya no figura como estable en GitHub. Revisa el canal.')
        require(public_command(None),'Fallo de la línea pública')
        print('Sin versión estable. Sigue activo el aviso de espera.')
        return
    deliver(target,trial)


if __name__=='__main__':
    main()
