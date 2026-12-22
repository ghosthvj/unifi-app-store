"""Prepara en local las notas de una versión de GitHub a partir del historial."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPO = 'https://github.com/jcastro/unifi-app-store'


def section(log, version):
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
        raise ValueError('Usa un número de versión completo, por ejemplo 1.4.8.')
    prefix = f'[{version}]({REPO}/releases/tag/v{version}) · '
    entries = [s for s in re.split(r'^## ', log, flags=re.M)[1:]
               if s.startswith(f'[{version}]')]
    if len(entries) != 1 or not entries[0].startswith(prefix):
        raise ValueError('Revisa la entrada y la etiqueta de esta versión en CHANGELOG.md.')
    text = entries[0].partition('\n')[2].strip()
    if not text:
        raise ValueError('Faltan las notas de la versión.')
    return text


def notes(version, directory, log):
    text = section(log, version)
    name = 'UniFi-App-Store-' + version
    archive = directory / (name + '.zip')
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if archive.with_suffix('.zip.sha256').read_text().strip() != digest + '  ' + archive.name:
        raise ValueError('La suma SHA-256 o el nombre del archivo no coinciden.')
    with zipfile.ZipFile(archive) as package:
        source = package.read(name + '/ucg.py').decode()
        if f'VERSION = "{version}"' not in source.splitlines() or package.testzip():
            raise ValueError('Revisa la versión y la integridad del ZIP.')
    return f"""{text}

### Descarga y comprobación

Descarga `{archive.name}` y `{archive.name}.sha256` en la sección **Assets**. Verifica la suma antes de descomprimir. Guarda una copia de UniFi y comprueba la compatibilidad antes de instalar.

**SHA-256** · `{digest}`

[Instrucciones de esta versión]({REPO}/blob/v{version}/README.md) · [Historial de cambios]({REPO}/blob/main/CHANGELOG.md) · [Guía visual actual]({REPO}/blob/main/docs/README.md)"""


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version', help='número sin la v inicial')
    parser.add_argument('--dist', type=Path, default=ROOT / 'dist', help='carpeta con el ZIP y su suma')
    args = parser.parse_args()
    try:
        print(notes(args.version, args.dist, (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')))
    except (ValueError, KeyError, OSError, zipfile.BadZipFile) as exc:
        sys.exit(f'No se generaron las notas. {exc}')
