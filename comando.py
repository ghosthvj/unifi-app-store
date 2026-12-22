#!/usr/bin/env python3
"""Genera un comando de instalación temporal para el propietario del repositorio privado."""
from __future__ import annotations
import argparse
import json
import re
import shlex
import shutil
import subprocess as sp
import sys
import urllib.error
import urllib.parse
import urllib.request

REPO='jcastro/unifi-app-store'
VERSION='1.4.11'
NAME='UniFi-App-Store-'+VERSION
HOSTS={'release-assets.githubusercontent.com','objects.githubusercontent.com'}
API='https://api.github.com/repos/'+REPO

class FirstHop(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def request(path,media,auth):
    opener=urllib.request.build_opener(FirstHop)
    req=urllib.request.Request(API+path,headers={'Accept':media,'User-Agent':'UniFi-App-Store-Owner',
                                                'Authorization':'Bearer '+auth})
    return opener.open(req,timeout=20)

def private_asset():
    if not shutil.which('gh'):raise ValueError('Instala GitHub CLI en tu ordenador y usa gh auth login.')
    token=sp.check_output(['gh','auth','token','--hostname','github.com'],text=True,stderr=sp.DEVNULL).strip()
    if not token:raise ValueError('Inicia sesión con gh auth login.')
    with request('/releases?per_page=100','application/vnd.github+json',token) as response:
        releases=json.load(response)
    matches=[x for x in releases if x['tag_name']=='v'+VERSION]
    if len(matches)!=1:raise ValueError('Versión no disponible')
    release=matches[0]
    item,=[a for a in release['assets'] if a['name']==NAME+'.zip' and a['state']=='uploaded']
    digest=item.get('digest') or ''
    if not re.fullmatch('sha256:[0-9a-f]{64}',digest):raise ValueError('El ZIP no tiene una huella verificable.')
    try:
        with request('/releases/assets/'+str(int(item['id'])),'application/octet-stream',token):
            raise ValueError('GitHub no ha generado un enlace temporal.')
    except urllib.error.HTTPError as error:
        if error.code not in (302,307):raise
        return error.headers['Location'],digest[7:]

def command(url,digest):
    dest=urllib.parse.urlsplit(url)
    if (dest.scheme!='https' or dest.netloc not in HOSTS or not dest.query or
        not re.fullmatch(r"[a-zA-Z0-9_./%:?=+&~-]+",url) or not re.fullmatch('[a-f0-9]{64}',digest)):
        raise ValueError('Origen o huella de la descarga no admitidos.')
    # Signed URL authorizes only this one ZIP. It is not a GitHub access token.
    pieces=[
      'set -eu','umask 077','export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',
      '[ "$(id -u)" = 0 ] && [ -d /data ] && [ -d /run/systemd/system ] && command -v ubnt-device-info >/dev/null || { echo "Abre Debug o SSH como administrador del gateway UniFi."; exit 1; }',
      '[ -t 0 ] && [ -t 1 ] || { echo "Pega esta línea en una terminal interactiva del gateway."; exit 1; }',
      'for x in bash python3 curl sha256sum; do command -v "$x" >/dev/null || { echo "Falta $x en el gateway."; exit 1; }; done',
      'd=$(mktemp -d /data/.app-store.XXXXXXXX)',
      "trap 'cd /data; rm -r -- \"$d\"' EXIT","trap 'exit 1' HUP TERM INT",'cd "$d"',
      "printf '%s\\n' 'url = \""+url+"\"' | curl -q --proto '=https' --proto-redir '=https' --max-time 150 --max-filesize 33554432 -fsSL -K - -o app.zip || { echo 'No se pudo descargar el ZIP. Comprueba Internet y genera un enlace nuevo si ha caducado.'; exit 1; }",
      "echo '"+digest+"  app.zip' | sha256sum -c --quiet || { echo 'El archivo no supera la verificación. Descarga una copia nueva.'; exit 1; }",
      'python3 -IB -m zipfile -e app.zip .','cd '+NAME,'bash ./instalar-router.sh </dev/tty']
    return '( '+ '; '.join(pieces)+' )'

def main():
    parser=argparse.ArgumentParser(description='Generar una línea para pegar en Debug o SSH de UniFi')
    parser.add_argument('--copiar',action='store_true',help='copiar al portapapeles de macOS')
    args=parser.parse_args()
    line=command(*private_asset())
    if args.copiar:
        sp.run(['pbcopy'],input=line,text=True,check=True)
        print('Comando temporal copiado. Pégalo en Debug o SSH del gateway. No lo compartas ni lo grabes.')
    else:
        print(line)

if __name__=='__main__':
    try:main()
    except (OSError,ValueError,TypeError,KeyError,sp.SubprocessError,urllib.error.URLError):
        sys.exit('No se pudo obtener el comando. Comprueba el acceso de gh a la publicación privada y vuelve a intentarlo.')
