#!/usr/bin/env python3
"""Build a distributable project archive without accessing GitHub or the router."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import stat
import runpy
import subprocess as sp
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
# This list is intentional. A worktree may contain local credentials and dumps.
FILES = """
.gitignore README.md COMPATIBILITY.md ADVANCED.md DISTRIBUTION.md TESTING.md
Install.command Copy-Command.command command.py install.sh setup.sh wizard.py selector.py install-gateway.sh router.py gateway/open gateway/updates.py gateway/updates.service UCG-Fiber.command compat.py ucg.py profile_import.py panel_access.py
gateway/movistar.py gateway/movistar.service docs/movistar.md tests/test_movistar.py
gateway/stopliga.py gateway/stopliga.service docs/stopliga.md tests/test_stopliga.py
gateway/local.service examples/summary.py gateway/__init__.py gateway/manage gateway/adguard.service gateway/dns.service gateway/tailscale.service gateway/panel.service gateway/panel.socket gateway/on-boot gateway/exercise gateway/lan.py gateway/ts_options.py
helper/main.go helper/LICENSE-Go helper/ucg-amd64 helper/ucg-arm helper/ucg-arm64
tools/build_package.py
tests/test_shortcut.py tests/test_memory.py
tests/test_addition.py tests/test_boot.py tests/test_catalog.py tests/test_extensions.py tests/test_compat.py tests/test_continuity.py tests/test_dhcp.py tests/test_diagnostics.py tests/test_menu.py tests/test_options.py tests/test_panel_access.py tests/test_pack.py tests/test_profiles.py tests/test_quiet_probe.py tests/test_walkthrough.py tests/test_recovery.py tests/test_router.py tests/test_app_independence.py tests/test_ucg.py tests/test_usage.py tests/test_wizard.py
""".split()
EXECUTABLE = set("""
Copy-Command.command Install.command UCG-Fiber.command command.py gateway/open gateway/manage gateway/on-boot
helper/ucg-amd64 helper/ucg-arm helper/ucg-arm64 install-gateway.sh wizard.py setup.sh install.sh router.py ucg.py
""".split())
SHELL = """
Install.command Copy-Command.command install.sh setup.sh install-gateway.sh gateway/open
gateway/manage gateway/on-boot UCG-Fiber.command gateway/exercise
""".split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(content):
    return hashlib.sha256(content).hexdigest()


def read_source(root, relative):
    file = root / relative
    require(relative in FILES and file.is_file() and file.resolve() == file,
            'Missing file or unsupported symlink · ' + relative)
    return file.read_bytes()


def version(contents):
    match = re.search(rb'^VERSION = "([0-9]+\.[0-9]+\.[0-9]+)"$', contents['ucg.py'], re.M)
    require(match, 'Missing version in ucg.py')
    v = match[1]
    require(b"VERSION='"+v+b"'\n" in contents['command.py'] and
            b'\nversion='+v+b'\n' in contents['install.sh'] and
            b'/v'+v+b'/install.sh' in contents['README.md'] and
            b'UniFi-App-Store-'+v+b'.zip.sha256' in contents['DISTRIBUTION.md'],
            'Check versions in commands and documentation')
    return v.decode('ascii')


def collect(root):
    require(len(FILES)==len(set(FILES)) and EXECUTABLE.issubset(FILES), 'Inconsistent file list')
    contents = {key:read_source(root,key) for key in FILES}
    # Updaters through 1.4.25 require each old filename in the ZIP. These
    # inert markers let them stage the upgrade and never enter a new install.
    for name in ('gateway/tsdns.py','gateway/tsdns.service'):
        contents[name]=b'# Retired in 1.4.26. Compatibility marker only.\n'
    # No directory scans. Only code explicitly registered by the project enters the ZIP.
    registry = runpy.run_path(str(root/'compat.py'))['REGISTRY']
    for key, service in registry.local.items():
        contents[f'apps/{key}.py'] = service.source(root)
    for path in EXECUTABLE:
        if path.startswith('helper/'):
            require(digest(contents[path]).encode('ascii') in contents['compat.py'],
                    'Unknown helper checksum · '+path)
    for path,body in contents.items():
        if not path.startswith('helper/ucg-'):
            require(not re.search(rb'-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----|\$2[abxy]\$[0-9]{2}\$[./a-zA-Z0-9]{53}',body),
                    'Check for sensitive data in '+path)
    name = 'UniFi-App-Store-'+version(contents)
    contents['SHA256SUMS'] = ''.join(digest(body)+'  '+path+'\n' for path,body in contents.items()).encode()
    return name,contents


def build(root, temp):
    name,contents = collect(root)
    target=temp/(name+'.zip')
    with zipfile.ZipFile(target,'x') as out:
        for path,body in contents.items():
            entry=zipfile.ZipInfo(name+'/'+path,(2026,12,21,0,0,0))
            entry.create_system=3
            entry.external_attr=(stat.S_IFREG | (0o755 if path in EXECUTABLE else 0o644))<<16
            out.writestr(entry,body,compress_type=zipfile.ZIP_DEFLATED,compresslevel=8)
    unpacked=temp/name
    with zipfile.ZipFile(target) as check:
        require(check.testzip() is None and check.namelist()==[name+'/'+k for k in contents],
                'Cannot verify ZIP')
        check.extractall(temp)
        for key,data in contents.items():
            require((unpacked/key).read_bytes()==data,'ZIP differs from '+key)
    for file in SHELL:
        sp.run(['sh' if file=='setup.sh' else 'bash','-n',file],cwd=unpacked,check=True)
    sp.run([sys.executable,'-EB','-m','unittest','discover','-s','tests'],cwd=unpacked,check=True)
    result=digest(target.read_bytes())+'  '+target.name+'\n'
    checksum=temp/(target.name+'.sha256')
    checksum.write_bytes(result.encode('ascii'))
    return (target,checksum)


def save(paths, dest):
    for src in paths:
        existing=dest/src.name
        require(not existing.is_symlink() and (not existing.exists() or
                (existing.is_file() and existing.read_bytes()==src.read_bytes())),
                'Different files for this version already exist in '+str(existing))
    for src in paths:
        existing=dest/src.name
        if not existing.exists():
            os.link(src,existing)
        print(existing)


def main():
    out=ROOT/'dist'
    require(not out.is_symlink(),'Output directory is a symlink')
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as d:
        paths=build(ROOT,Path(d))
        save(paths,out)
        print(paths[1].read_text().strip())


if __name__=='__main__':
    try: main()
    except (ValueError,OSError,zipfile.BadZipFile,sp.CalledProcessError) as exc:
        sys.exit('Build stopped · '+str(exc))
