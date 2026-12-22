"""Prepare GitHub release notes locally from the changelog."""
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
        raise ValueError('Use a full version number, such as 1.4.8.')
    prefix = f'[{version}]({REPO}/releases/tag/v{version}) · '
    entries = [s for s in re.split(r'^## ', log, flags=re.M)[1:]
               if s.startswith(f'[{version}]')]
    if len(entries) != 1 or not entries[0].startswith(prefix):
        raise ValueError('Check the entry and tag for this release in CHANGELOG.md.')
    text = entries[0].partition('\n')[2].strip()
    if not text:
        raise ValueError('Missing release notes.')
    return text


def notes(version, directory, log):
    text = section(log, version)
    name = 'UniFi-App-Store-' + version
    archive = directory / (name + '.zip')
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if archive.with_suffix('.zip.sha256').read_text().strip() != digest + '  ' + archive.name:
        raise ValueError('SHA-256 checksum or file name mismatch.')
    with zipfile.ZipFile(archive) as package:
        source = package.read(name + '/ucg.py').decode()
        if f'VERSION = "{version}"' not in source.splitlines() or package.testzip():
            raise ValueError('Check the ZIP version and integrity.')
    return f"""{text}

### Quick start

[Follow the installation guide]({REPO}/blob/v{version}/README.md#quick-start) to run the wizard in UniFi Debug or a local SSH session. Back up UniFi and check compatibility first.

For a manual download, use `{archive.name}` and `{archive.name}.sha256` under **Assets**. Verify the checksum before extracting the ZIP.

**SHA-256** · `{digest}`

[Visual guide]({REPO}/blob/main/docs/README.md) · [Changelog]({REPO}/blob/main/CHANGELOG.md)"""


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version', help='version number without the leading v')
    parser.add_argument('--dist', type=Path, default=ROOT / 'dist', help='directory containing the ZIP and its checksum')
    args = parser.parse_args()
    try:
        print(notes(args.version, args.dist, (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')))
    except (ValueError, KeyError, OSError, zipfile.BadZipFile) as exc:
        sys.exit(f'Could not generate release notes. {exc}')
