"""Test the sample's actual systemd unit on a disposable GitHub-hosted Linux VM only."""
import os
from pathlib import Path
import secrets
import shutil
import subprocess as sp
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import compat
import ucg


def command(*args, check=True):
    return sp.run(['sudo','-n',*args],check=check,timeout=30,text=True,capture_output=True)


def exercise(root):
    sample = compat.SAMPLE_SERVICE
    source = root/'apps'
    source.mkdir(mode=0o700)
    shutil.copyfile(ROOT/'examples/resumen.py',source/'resumen.py')
    ucg.REGISTRY = compat.Registry((sample,))
    ucg.ROOT = root
    (key, _, code, unit, answers), = ucg.local_payload('resumen',{'resumen':{'interval':'60'}})
    folder = root/'current/local'
    folder.mkdir(parents=True)
    (folder/(key+'.py')).write_bytes(code)
    config = source/(key+'.json')
    config.write_bytes(answers)

    # Replace only the on-device precondition and storage prefix. No UniFi OS on this VM.
    precondition = 'ExecCondition=+/data/ucg-fiber/current/manage startup local'
    text = unit.decode()
    if text.count(precondition) != 1:
        raise ValueError('Revisa la comprobación de arranque del gateway')
    text = text.replace(precondition,'ExecCondition=/usr/bin/true').replace('/data/ucg-fiber/',str(root)+'/')
    name = 'uas-ci-'+secrets.token_hex(5)+'.service'
    definition = root/name
    definition.write_text(text)
    runtime = '/run/systemd/system/'+name

    def prop(field):
        return command('systemctl','show',name,'--value','-p',field).stdout.strip()

    def check_running():
        command('systemctl','is-active','--quiet',name)
        pid = int(prop('MainPID'))
        if pid<=1 or not Path('/proc',str(pid)).stat().st_uid:
            raise RuntimeError('La aplicación debe ejecutarse sin privilegios')
        if command('readlink',f'/proc/{pid}/ns/net').stdout == command('readlink','/proc/1/ns/net').stdout:
            raise RuntimeError('La aplicación no tiene una red aislada')
        if int(prop('MemoryMax')) != 64*1024**2 or prop('NoNewPrivileges')!='yes':
            raise RuntimeError('Faltan restricciones de ejecución')
        return pid

    command('install','-m','0644',str(definition),runtime)
    try:
        command('systemctl','daemon-reload')
        command('systemctl','start',name)
        pid = check_running()
        command('systemctl','restart',name)
        if check_running()==pid or config.read_bytes()!=answers:
            raise RuntimeError('No se pudo reiniciar conservando la configuración')
        if 'Carga media' not in command('journalctl','--no-pager','-u',name).stdout:
            raise RuntimeError('La aplicación no produjo el resultado esperado')
        config.write_text('{"interval":"incorrecto"}')
        if command('systemctl','restart',name,check=False).returncode==0:
            raise RuntimeError('Se aceptó una configuración incorrecta')
        command('systemctl','stop',name)
        command('systemctl','reset-failed',name,check=False)
        config.write_bytes(answers)
        command('systemctl','start',name)
        check_running()
        print('Resumen local · arranque, permisos, memoria, aislamiento, reinicio y recuperación correctos')
    finally:
        command('systemctl','stop',name,check=False)
        command('systemctl','reset-failed',name,check=False)
        command('rm','-f','--',runtime)
        command('systemctl','daemon-reload')


if __name__ == '__main__':
    if (sys.platform!='linux' or os.getuid()==0 or os.getenv('GITHUB_ACTIONS')!='true'
            or os.getenv('RUNNER_ENVIRONMENT')!='github-hosted'):
        sys.exit('Prueba reservada a las máquinas temporales Linux de GitHub Actions.')
    try:
        with tempfile.TemporaryDirectory(prefix='uas-ci-',dir='/tmp') as tmp:
            exercise(Path(tmp))
    except sp.CalledProcessError as exc:
        sys.exit(f'Falló {exc.cmd[2]} · {exc.stderr.strip()}')
