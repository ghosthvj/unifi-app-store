"""Publish only stable releases that passed the repository checks."""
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
import verify as check

ORIGIN = 'https://unifi.jonatancastro.com'
REPO = 'jcastro/unifi-app-store'
LIMIT = 25 * 1024**2
# Exclude internal docs, distribution code and owner tools.
FILES = """
install.sh install-gateway.sh wizard.py selector.py router.py compat.py ucg.py panel_access.py profile_import.py
gateway/open gateway/updates.py gateway/updates.service gateway/manage gateway/local.service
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
        require(number(trial), 'Enter a preview tag such as v1.4.11')
    ready = [r for r in releases if r.get('draft') is False and number(r.get('tag_name'))
             and (r['tag_name'] == trial if trial else r.get('prerelease') is False)]
    if not ready:
        require(not trial, 'The preview release is missing or still a draft')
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
    require(re.fullmatch('[a-f0-9]{40}',sha),'Invalid commit')
    runs = rest('/actions/workflows/checks.yml/runs?event=release&head_sha='+sha+'&per_page=100')['workflow_runs']
    candidates = [r for r in runs if r['event']=='release' and r['head_branch']==tag and r['head_sha']==sha]
    require(candidates and candidates[0]['conclusion']=='success','No successful release checks for '+tag)
    when = candidates[0]['updated_at']
    require(all(a['updated_at'] <= when for a in release['assets']),'Release files changed after testing')
    print('Checks verified',tag,candidates[0]['html_url'],flush=True)


def minimal(archive, tag):
    require(number(tag),'Invalid tag')
    base = 'UniFi-App-Store-'+tag[1:]+'/'
    with zipfile.ZipFile(io.BytesIO(archive)) as source:
        names = source.namelist()
        require(len(names)==len(set(names)), 'Duplicate ZIP entries')
        members = FILES + sorted(n[len(base):] for n in names
                                 if n.startswith(base) and re.fullmatch(r'apps/[a-z][a-z0-9_]{0,40}\.py',n[len(base):]))
        parts = {}
        for name in members:
            info = source.getinfo(base+name)
            require(info.file_size<=12*1024**2 and stat.S_ISREG(info.external_attr>>16),'Unexpected item')
            parts[name] = source.read(info)
        require(('VERSION = "'+tag[1:]+'"').encode() in parts['ucg.py'].splitlines(),'Unexpected internal version')
        manifest = b''.join((hashlib.sha256(data).hexdigest()+'  '+name+'\n').encode()
                            for name,data in parts.items())
        original = set(source.read(base+'SHA256SUMS').splitlines())
        require(set(manifest.splitlines())<=original,'Manifest mismatch')
        parts['SHA256SUMS'] = manifest
    output = io.BytesIO()
    with zipfile.ZipFile(output,'w') as package:
        for name,data in parts.items():
            entry = zipfile.ZipInfo(base+name,(2026,1,1,0,0,0))
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o600)<<16
            package.writestr(entry,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=8)
    require(0 < output.tell() <= LIMIT, 'Package too large')
    return output.getvalue()


def same_release(one, two):
    """Downloading an asset changes its counter even when its contents stay the same."""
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
            require(same_release(current,release), 'The release changed during verification')
            return json.dumps(current)
        check.download(tag,name,target,api)
        data = (target/(name+'.zip')).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        require((target/(name+'.zip.sha256')).read_text().strip()==digest+'  '+name+'.zip','Incorrect checksum')
        require(digest in release['body'],'Checksum missing from verified release notes')
        return minimal(data,tag)


class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def oidc(path):
    endpoint = os.environ['ACTIONS_ID_TOKEN_REQUEST_URL']+'&audience='+urllib.parse.quote(ORIGIN+path,safe='')
    req = urllib.request.Request(endpoint,headers={'Authorization':'Bearer '+os.environ['ACTIONS_ID_TOKEN_REQUEST_TOKEN']})
    with urllib.request.build_opener(Direct).open(req, timeout=20) as r:
        token = json.load(r)['value']
    require(re.fullmatch(r'[\w-]+\.[\w-]+\.[\w-]+',token),'Invalid identity')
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
        require(res.status==200 and len(body)<=limit,'Unexpected response')
        return body


def unavailable(path):
    try:
        call(path,limit=LIMIT)
    except urllib.error.HTTPError as error:
        if error.code==404:
            return
        raise
    raise ValueError('The public URL exposed an unpublished download')


def public_command(current):
    # Use the same HTTPS client for publishing and downloading.
    body = call('/')
    if current:
        ok = b'--check' in body
    else:
        # Only accept the exact original standby response or the new inert script.
        legacy = '92df274315ac6c53d1e8ea5e09b635efc2fa0a1c2effb4981e6364d81b795bc7'
        standby = b"# UniFi App Store\nprintf '%s\\n' 'No stable release yet. Nothing was installed.' >&2\nfalse\n"
        ok = body == standby or hashlib.sha256(body).hexdigest() == legacy
    print('URL status from GitHub', 'OK' if ok else 'unexpected',flush=True)
    return ok


def rendered(prefix,private):
    template = (HERE.parent/'channel'/'launch.sh').read_text(encoding='utf-8')
    version,digest = prefix.split('/')[-2:]
    header = "headers['Authorization'] = 'Bearer ' + os.environ['UNIFI_PREVIEW']" if private else ''
    return (template.replace('@VERSION@',version).replace('@DIGEST@',digest)
            .replace('@URL@',ORIGIN+prefix+'/app.zip').replace('@AUTH@',header)).encode()


def exercise(script,prefix,token=''):
    known = rendered(prefix,bool(token))
    print('Launcher received',len(script),hashlib.sha256(script).hexdigest(),flush=True)
    require(script==known,'The launcher differs from the one verified on main. Check the Worker version.')
    # Do not pass through GitHub or publisher credentials.
    env = dict(PATH='/usr/bin:/bin',LANG='C.UTF-8',NO_COLOR='1',TERM='dumb',UNIFI_PREVIEW=token)
    proc = sp.run(['bash','-s','--','--check'],input=script,capture_output=True,env=env,timeout=185)
    text = proc.stdout.decode('utf-8',errors='replace')
    if proc.returncode:
        print('Launcher exit code',proc.returncode, 'HTTP',re.findall(rb'HTTP (\d{3})',proc.stderr))
    require(proc.returncode==0 and all(s in text for s in ('AdGuard Home','Tailscale','App setup',
            'Filter DNS ·','Link after setup ·','On the gateway, downloads','No changes were made')), 'Installer walkthrough failed')
    print('Download, SHA-256, package contents and two-app walkthrough verified',flush=True)


def read_current():
    meta = json.loads(call('/version.json'))
    if meta == {'estable': None}:  # Original standby endpoint
        return None
    require('stable' in meta, 'Invalid version response')
    return meta['stable']


def deliver(release,trial):
    tag = release['tag_name']
    require(trial==tag if trial else release['prerelease'] is False,'Cannot promote a prerelease')
    require(release['draft'] is False and number(tag),'Invalid tag or draft')
    eligible(release)
    current = read_current()
    visible = public_command(current)
    require(visible,'The external console did not receive the expected launcher')
    if current and not trial:
        if current['version']==tag[1:]:
            print('This stable release is already live',tag)
            return
        require(number(tag)>number('v'+current['version']),'Downgrades are not allowed')
    data = bundle(release)
    digest = hashlib.sha256(data).hexdigest()
    prefix = ('/preview/' if trial else '/stable/')+tag[1:]+'/'+digest
    path = prefix+'/app.zip'
    print('Preparing',tag,'private preview' if trial else 'stable',len(data),'bytes',digest,flush=True)
    token = oidc(prefix)
    require(call(path,token,'PUT',data)==b'OK','Upload rejected')
    unavailable(path)
    print('Anonymous access to staged files is blocked',flush=True)
    # KV writes can take time to propagate.
    for attempt in range(8):
        try:
            require(call(path,token,limit=LIMIT)==data,'The downloaded ZIP differs from the upload')
            break
        except urllib.error.HTTPError as e:
            if e.code!=404 or attempt==7:raise
            time.sleep(10)
    exercise(call(prefix+'/launch.sh', token),prefix,token)
    if trial:
        unavailable(prefix+'/launch.sh')
        unavailable(path)
        require(read_current()==current,'Public release changed during the preview')
        print('Private preview passed · Public release unchanged · Expires in 15 minutes')
        return
    require(same_release(select(rest('/releases?per_page=100',True)),release),'The selected stable release changed')
    eligible(release)
    require(call(prefix+'/activate',token,'POST',b'')==b'OK','Publication was not confirmed')
    for _ in range(10):
        if read_current()==dict(version=tag[1:],sha=digest):
            exercise(call('/'),prefix)
            print('Public release verified',tag)
            return
        time.sleep(8)
    raise ValueError('Waiting for the stable release to propagate')


def main():
    require(os.environ.get('GITHUB_REPOSITORY')==REPO and os.environ.get('GITHUB_REF')=='refs/heads/main',
            'Run only from main in the original repository')
    trial = os.environ.get('PREVIEW','')
    target = select(rest('/releases?per_page=100',True),trial)
    if not target:
        require(read_current() is None,'GitHub no longer marks the published version as stable. Check the channel.')
        require(public_command(None),'Public command failed')
        print('No stable release yet. The waiting message is still active.')
        return
    deliver(target,trial)


if __name__=='__main__':
    main()
