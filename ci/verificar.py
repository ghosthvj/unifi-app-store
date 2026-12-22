"""Check source, release notes and artifacts. Never execute files from a published ZIP."""
from __future__ import annotations

import argparse
from datetime import date
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess as sp
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import crear_paquete as pack
from tools import notas_version as notes

NUMBER = r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)'
MAX_ARCHIVE = 32 * 1024**2


def require(condition, message):
    if not condition:
        raise ValueError(message)


def history(text, version, tag=''):
    require(re.fullmatch(NUMBER, version), 'La versión del instalador no es válida')
    require(not tag or tag == 'v'+version, 'La etiqueta no corresponde a la versión del instalador')
    headers = re.findall(r'^## (\[.*)$', text, flags=re.M)
    require(headers, 'Falta una versión en CHANGELOG.md')
    last = None
    for header in headers:
        match = re.fullmatch(r'\[('+NUMBER+r')\]\('+re.escape(notes.REPO)+
                             r'/releases/tag/v\1\) · (\d{4}-\d\d-\d\d)', header)
        require(match, 'Revisa la etiqueta, el enlace y la fecha de CHANGELOG.md')
        number = tuple(map(int, match[1].split('.')))
        date.fromisoformat(match[2])
        require(last is None or number < last, 'Hay versiones duplicadas o desordenadas en CHANGELOG.md')
        if last is None:
            require(match[1] == version, 'El primer cambio de CHANGELOG.md debe ser la versión del instalador')
        last = number
    return notes.section(text, version)


def sources(root, tag=''):
    name, files = pack.collect(root)
    version = pack.version(files)
    text = (root/'CHANGELOG.md').read_text(encoding='utf-8')
    history(text, version, tag)
    require('/v'+version+'/install.sh' in (root/'docs/instalacion.md').read_text(encoding='utf-8'),
            'El enlace de instalación de la guía está desactualizado')
    require(files['COMPATIBILIDAD.md'].decode().splitlines()[0].endswith(' '+version),
            'La guía de compatibilidad usa otra versión')
    missing = {p.relative_to(root).as_posix() for p in (root/'tests').rglob('test_*.py')} - files.keys()
    require(not missing,'Faltan pruebas en el ZIP. Revisa la lista de tools/crear_paquete.py')
    for path in [root/'README.md', root/'AVANZADO.md', *(root/'docs').glob('*.md')]:
        for link in re.findall(r'\]\(([^ )]+)\)',path.read_text(encoding='utf-8')):
            local = link.partition('#')[0]
            if not local or ':' in local:
                continue
            target = (path.parent/local).resolve()
            require(target.is_relative_to(root) and (target.is_dir() if local.endswith('/') else target.is_file()),
                    'Revisa los enlaces locales y capturas de '+str(path.relative_to(root)))
    return name, version, files, text


def check_zip(path, name, files):
    """Compare contents and permission bits, independent of zlib and the build OS."""
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= MAX_ARCHIVE,
            'ZIP ausente o demasiado grande para el instalador')
    with zipfile.ZipFile(path) as archive:
        require(archive.namelist() == [name+'/'+key for key in files],
                'La lista de archivos no coincide con la versión etiquetada')
        for key, body in files.items():
            entry = archive.getinfo(name+'/'+key)
            mode = (stat.S_IFREG | (0o755 if key in pack.EXECUTABLE else 0o644))
            require(entry.external_attr >> 16 == mode,'Permisos incorrectos en '+key)
            require(entry.file_size == len(body) and archive.read(entry) == body,
                    'El archivo no coincide con el código de la etiqueta · '+key)


def check_assets(directory, source, body=None):
    name, version, files, log = source
    path = directory/(name+'.zip')
    check_zip(path, name, files)
    generated = notes.notes(version, directory, log)
    if body is not None:
        require(body.replace('\r\n','\n').strip() == generated.strip(),
                'Las notas de la publicación difieren del historial o de la huella del ZIP')
    return generated


def download(tag, name, target, api):
    meta = json.loads(api('/releases/tags/'+tag, False))
    require(meta['tag_name'] == tag and not meta['draft'], 'La versión solicitada no está publicada')
    assets = meta['assets']
    for suffix, limit in (('.zip', MAX_ARCHIVE),('.zip.sha256', 512)):
        filename = name+suffix
        matches = [item for item in assets if item['name'] == filename]
        require(len(matches)==1, 'Falta un adjunto único · '+filename)
        item = matches[0]
        require(item['state']=='uploaded' and 0 < item['size'] <= limit,
                'Estado o tamaño incorrecto · '+filename)
        data = api('/releases/assets/'+str(int(item['id'])), True)
        require(len(data)==item['size'] and 'sha256:'+pack.digest(data)==item['digest'],
                'El adjunto no coincide con la huella de GitHub · '+filename)
        (target/filename).write_bytes(data)
    require(isinstance(meta.get('body'),str) and meta['body'].strip(), 'Faltan las notas de publicación')
    return meta['body']


def api(path, binary):
    media = 'application/octet-stream' if binary else 'application/vnd.github+json'
    return sp.check_output(['gh','api','-H','Accept: '+media,
                            'repos/'+os.environ['GITHUB_REPOSITORY']+path],timeout=120)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['source','package','release'])
    parser.add_argument('--tag',default='')
    args = parser.parse_args()
    source = sources(ROOT,args.tag)
    name, version = source[:2]
    if args.action=='package':
        directory = ROOT/'dist'
        body = check_assets(directory,source)
        (directory/'notas.md').write_text(body+'\n',encoding='utf-8')
        result = 'ZIP, suma SHA-256 y notas generadas desde CHANGELOG.md'
    elif args.action=='release':
        require(args.tag == 'v'+version, 'Se necesita la etiqueta de la publicación')
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            body = download(args.tag,name,directory,api)
            check_assets(directory,source,body)
        result = 'Publicación de GitHub, notas, adjuntos y archivos de la etiqueta verificados'
    else:
        result = 'Versión, historial, enlaces, capturas e inventario de pruebas verificados'
    print(f'{version} · {result}')
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as summary:
            print(f'- **{version}** · {result}',file=summary)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, sp.SubprocessError, zipfile.BadZipFile) as exc:
        sys.exit('Revisión detenida · '+str(exc))
