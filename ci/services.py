"""Run the real, pinned binaries in disposable Linux network and PID namespaces."""
from pathlib import Path
import os
import platform
import subprocess as sp
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ucg
from gateway import updates, lan


def trial(profile, arch, directory, *, existing=None):
    base = directory / (profile if not existing else existing + '-then-' + profile)
    base.mkdir(mode=0o700)
    archive = directory / (base.name + '.tar.gz')
    selected = ucg.REGISTRY.members(profile)
    first = ucg.config(ucg.credentials(True), trial=True) if 'adguard' in selected else None
    ucg.package(archive, first, arch=arch, apps=profile, existing=existing)
    with tarfile.open(archive) as bundle:
        bundle.extractall(base, filter='data')
    sp.run(['sha256sum', '-c', '--quiet', 'SHA256SUMS'], cwd=base, check=True)
    for name, owner in (('AdGuardHome', 'adguard'), ('tailscaled', 'tailscale'), ('tailscale', 'tailscale')):
        if (base / name).is_file() != (owner in selected):
            raise RuntimeError(f'{profile} · incorrect selection of {name}')
    # Only the namespace setup needs privileges. Drop them before starting any binary.
    if existing:
        target = directory / (base.name + '-merged')
        target.mkdir()
        original = directory / existing
        if updates.extend(original,base,target) != 'both':
            raise RuntimeError('Expected both applications after addition')
        for app in updates.NAMES:
            source = original if app == existing else base
            for name in updates.NAMES[app]:
                if updates.sha(source/name) != updates.sha(target/name):
                    raise RuntimeError('An installed app was replaced')
        # Run the merged release with an isolated, deterministic test config.
        (target/'init.yaml').write_bytes(ucg.config(ucg.credentials(True),trial=True))
        updates.inventory(target)
        base=target
        selected=ucg.REGISTRY.members('both')
    # Killing its PID 1 also disposes of a leftover child on timeout.
    setup = '''
        ip link set lo up
        exec setpriv --reuid="$1" --regid="$2" --clear-groups --bounding-set=-all --no-new-privs \
            env -i HOME="$PWD" PATH=/usr/bin:/bin:/usr/sbin:/sbin \
            timeout -k 5s 85s /bin/bash ./manage trial-worker
    '''
    run = sp.run(['sudo', '-n', 'unshare', '--net', '--pid', '--fork', '--kill-child',
                  '--mount-proc', '/bin/bash', '-ec', setup, 'ci', str(os.getuid()), str(os.getgid())],
                 cwd=base, text=True, stdout=sp.PIPE, check=False, timeout=100)
    print(run.stdout, flush=True)
    run.check_returncode()
    if profile=='adguard' and not existing:
        # Validate a complete backup and a truncated file with the real app.
        # Run without privileges. The live configuration is never used.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'current').symlink_to(base.resolve())
            (root/'agh').mkdir()
            cfg=root/'agh/AdGuardHome.yaml'
            cfg.write_bytes(first)
            previous=lan.D
            lan.D=root
            try:
                assert lan.config_valid(cfg)
                original=cfg.read_bytes()
                assert b'\nusers:\n' in original and b'\nauth_attempts:' in original
                lan.config_snapshot(True)
                # End the file inside a quoted scalar so --check-config must fail.
                offset=original.index(b'\nauth_attempts:')
                cut=original.index(b'"',offset)+1
                cfg.write_bytes(original[:cut])
                assert not lan.config_valid(cfg)
                lan.config_snapshot(False)
                assert cfg.read_bytes()==original and lan.config_valid(cfg)
                print('Real AdGuard configuration recovery passed')
            finally:
                lan.D=previous
        sp.run(['sudo','-n','unshare','--net','--pid','--fork','--kill-child','--mount-proc',
                '/usr/bin/python3','-IB',str(ROOT/'ci/dns_recovery.py'),str(base),
                str(os.getuid()),str(os.getgid())],check=True,timeout=60)
    expected = ['loopback only', 'Test complete without registration or LAN rules']
    if 'adguard' in selected:
        expected += ['DNS blocking verified over UDP and TCP', 'HTTP 401', 'Local DNS response 192.0.2.123 verified']
    if 'tailscale' in selected:
        expected.append('Tailscale · NeedsLogin')
    for line in expected:
        if line not in run.stdout:
            raise RuntimeError(f'{profile} · missing check for {line}')


if __name__ == '__main__':
    if sys.platform != 'linux' or os.getuid() == 0:
        sys.exit('Run as a non-root Linux user with sudo and unshare.')
    arch = {'x86_64': 'amd64', 'aarch64': 'arm64'}[platform.machine()]
    with tempfile.TemporaryDirectory(prefix='uas-', dir='/tmp') as tmp:
        ucg.CACHE = Path(tmp) / 'cache'
        for profile in ('adguard', 'tailscale', 'both'):
            print(f'::group::{profile} · {arch}', flush=True)
            try:
                trial(profile, arch, Path(tmp))
            finally:
                print('::endgroup::', flush=True)
        for old,new in (('adguard','tailscale'),('tailscale','adguard')):
            print(f'::group::{old} → {new} · {arch}',flush=True)
            try:
                trial(new,arch,Path(tmp),existing=old)
            finally:
                print('::endgroup::',flush=True)
