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


def trial(profile, arch, directory):
    base = directory / profile
    base.mkdir(mode=0o700)
    archive = directory / (profile + '.tar.gz')
    selected = ucg.REGISTRY.members(profile)
    first = ucg.config(ucg.credentials(True), trial=True) if 'adguard' in selected else None
    ucg.package(archive, first, arch=arch, apps=profile)
    with tarfile.open(archive) as bundle:
        bundle.extractall(base, filter='data')
    sp.run(['sha256sum', '-c', '--quiet', 'SHA256SUMS'], cwd=base, check=True)
    for name, owner in (('AdGuardHome', 'adguard'), ('tailscaled', 'tailscale'), ('tailscale', 'tailscale')):
        if (base / name).is_file() != (owner in selected):
            raise RuntimeError(f'{profile} · selección incorrecta de {name}')
    # Only the namespace setup needs privileges. Drop them before starting any binary.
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
    expected = ['solo loopback activa', 'Fin de la prueba sin registro ni reglas LAN']
    if 'adguard' in selected:
        expected += ['bloqueo UDP y TCP verificado', 'HTTP 401', 'Respuesta DNS local 192.0.2.123 correcta']
    if 'tailscale' in selected:
        expected.append('Tailscale · NeedsLogin')
    for line in expected:
        if line not in run.stdout:
            raise RuntimeError(f'{profile} · falta la comprobación de {line}')


if __name__ == '__main__':
    if sys.platform != 'linux' or os.getuid() == 0:
        sys.exit('Se requiere una cuenta sin privilegios en Linux con sudo y unshare.')
    arch = {'x86_64': 'amd64', 'aarch64': 'arm64'}[platform.machine()]
    with tempfile.TemporaryDirectory(prefix='uas-', dir='/tmp') as tmp:
        ucg.CACHE = Path(tmp) / 'cache'
        for profile in ('adguard', 'tailscale', 'both'):
            print(f'::group::{profile} · {arch}', flush=True)
            try:
                trial(profile, arch, Path(tmp))
            finally:
                print('::endgroup::', flush=True)
