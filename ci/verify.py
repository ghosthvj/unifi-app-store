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
from tools import build_package as pack
from tools import release_notes as notes

NUMBER = r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)'
MAX_ARCHIVE = 32 * 1024**2


def require(condition, message):
    if not condition:
        raise ValueError(message)


def history(text, version, tag=''):
    require(re.fullmatch(NUMBER, version), 'Invalid installer version')
    require(not tag or tag == 'v'+version, 'The tag does not match the installer version')
    headers = re.findall(r'^## (\[.*)$', text, flags=re.M)
    require(headers, 'Missing version in CHANGELOG.md')
    last = None
    for header in headers:
        match = re.fullmatch(r'\[('+NUMBER+r')\]\('+re.escape(notes.REPO)+
                             r'/releases/tag/v\1\) · (\d{4}-\d\d-\d\d)', header)
        require(match, 'Check the tag, link and date in CHANGELOG.md')
        number = tuple(map(int, match[1].split('.')))
        date.fromisoformat(match[2])
        require(last is None or number < last, 'Duplicate or out-of-order versions in CHANGELOG.md')
        if last is None:
            require(match[1] == version, 'The first entry in CHANGELOG.md must match the installer version')
        last = number
    return notes.section(text, version)


def sources(root, tag=''):
    name, files = pack.collect(root)
    version = pack.version(files)
    text = (root/'CHANGELOG.md').read_text(encoding='utf-8')
    history(text, version, tag)
    require('/v'+version+'/install.sh' in (root/'docs/installation.md').read_text(encoding='utf-8'),
            'Outdated installer link in the guide')
    require(files['COMPATIBILITY.md'].decode().splitlines()[0].endswith(' '+version),
            'The compatibility guide lists a different version')
    missing = {p.relative_to(root).as_posix() for p in (root/'tests').rglob('test_*.py')} - files.keys()
    require(not missing,'Tests missing from ZIP. Check tools/build_package.py')
    for path in [root/'README.md', root/'ADVANCED.md', *(root/'docs').glob('*.md')]:
        for link in re.findall(r'\]\(([^ )]+)\)',path.read_text(encoding='utf-8')):
            local = link.partition('#')[0]
            if not local or ':' in local:
                continue
            target = (path.parent/local).resolve()
            require(target.is_relative_to(root) and (target.is_dir() if local.endswith('/') else target.is_file()),
                    'Check local links and screenshots in '+str(path.relative_to(root)))
    return name, version, files, text


def check_zip(path, name, files):
    """Compare contents and permission bits, independent of zlib and the build OS."""
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= MAX_ARCHIVE,
            'Installer ZIP missing or too large')
    with zipfile.ZipFile(path) as archive:
        require(archive.namelist() == [name+'/'+key for key in files],
                'File list differs from the tagged release')
        for key, body in files.items():
            entry = archive.getinfo(name+'/'+key)
            mode = (stat.S_IFREG | (0o755 if key in pack.EXECUTABLE else 0o644))
            require(entry.external_attr >> 16 == mode,'Incorrect permissions for '+key)
            require(entry.file_size == len(body) and archive.read(entry) == body,
                    'File differs from the tagged source · '+key)


def check_assets(directory, source, body=None):
    name, version, files, log = source
    path = directory/(name+'.zip')
    check_zip(path, name, files)
    generated = notes.notes(version, directory, log)
    if body is not None:
        require(body.replace('\r\n','\n').strip() == generated.strip(),
                'Release notes differ from the changelog or the ZIP checksum')
    return generated


def download(tag, name, target, api):
    meta = json.loads(api('/releases/tags/'+tag, False))
    require(meta['tag_name'] == tag and meta.get('draft') is False and meta.get('prerelease') is False,
            'Expected a published stable release for '+tag)
    assets = meta['assets']
    for suffix, limit in (('.zip', MAX_ARCHIVE),('.zip.sha256', 512)):
        filename = name+suffix
        matches = [item for item in assets if item['name'] == filename]
        require(len(matches)==1, 'Expected exactly one asset · '+filename)
        item = matches[0]
        require(item['state']=='uploaded' and 0 < item['size'] <= limit,
                'Incorrect status or size · '+filename)
        data = api('/releases/assets/'+str(int(item['id'])), True)
        require(len(data)==item['size'] and 'sha256:'+pack.digest(data)==item['digest'],
                'Asset does not match the GitHub checksum · '+filename)
        (target/filename).write_bytes(data)
    require(isinstance(meta.get('body'),str) and meta['body'].strip(), 'Missing release notes')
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
        (directory/'notes.md').write_text(body+'\n',encoding='utf-8')
        result = 'ZIP, SHA-256 checksum and release notes generated from CHANGELOG.md'
    elif args.action=='release':
        require(args.tag == 'v'+version, 'A release tag is required')
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            body = download(args.tag,name,directory,api)
            check_assets(directory,source,body)
        result = 'GitHub release, notes, assets and tagged files verified'
    else:
        result = 'Version, changelog, links, screenshots and test inventory verified'
    print(f'{version} · {result}')
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as summary:
            print(f'- **{version}** · {result}',file=summary)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, sp.SubprocessError, zipfile.BadZipFile) as exc:
        sys.exit('Check stopped · '+str(exc))
