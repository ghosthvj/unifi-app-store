"""Use actual systemd on a disposable GitHub runner. Never install vendor software."""
from pathlib import Path
import os
import platform
import secrets
import subprocess as sp
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from gateway.updates import refresh_manifest


def run(*args,check=True):
    return sp.run(['sudo','-n',*map(str,args)],text=True,capture_output=True,check=check,timeout=40)


def test(source):
    prefix='uas-'+secrets.token_hex(7)+'-'
    data=Path('/var/lib')/(prefix+'boot')
    local_bin=data.with_name(prefix+'bin')
    shortcut=local_bin/'unifistore'
    units=Path('/run/systemd/system')
    service=prefix+'recovery.service'
    timer=prefix+'recovery.timer'
    app=prefix+'app-summary.service'
    release=source/'rel.test'
    script=release/'manage'
    (release/'local').mkdir(parents=True)
    (source/'current').symlink_to('rel.test')
    (source/'apps').mkdir()
    (source/'apps/summary.json').write_text('{"interval":"60"}')
    (source/'owner').write_text('# ucg-fiber-tools v1\n')
    (source/'enabled').touch()
    (release/'components').write_text('summary\n')
    (release/'versions').write_text('Test\n')
    (release/'architecture').write_text({'x86_64':'amd64','aarch64':'arm64'}[platform.machine()]+'\n')
    # Substitute only the UniFi inventory and paths. Keep permissions, real
    # service conditions, file validation, timers and application isolation.
    overrides="""
ubnt-device-info() {
    if [[ $1 == model ]]; then echo 'Cloud Gateway Max'
    else cat "$D/firmware"; fi
}
dpkg-query() {
    if [[ $3 == unifi-native ]]; then echo 'install ok installed 1:15.2.3-7'
    else return 1; fi
}
systemctl() { case " $* " in *" enable "*|*" disable "*) command systemctl --runtime "$@" ;; *) command systemctl "$@" ;; esac; }
connectivity() { echo 'Test network offline'; }
"""
    def adapt(name):
        return (ROOT/'gateway'/name).read_text().replace('ucgf-',prefix).replace(
            '/data/ucg-fiber',str(data)).replace('/data/on_boot.d',str(data/'no-hooks')).replace(
            '/usr/local/bin/unifistore',str(shortcut)).replace(
            '/etc/systemd/system',str(units)).replace(' /data ',f' {data} ').replace(' -T /data)',f' -T {data})')
    body=adapt('manage').replace('LOCAL_KEYS=()','LOCAL_KEYS=(summary)')
    split=body.index('\ncase "${1:-}" in\n    trial|exercise|')
    script.write_text(body[:split]+overrides+body[split:])
    script.chmod(0o700)
    (release/'open').write_text('#!/bin/sh\necho offline-test\n')
    (release/'open').chmod(0o700)
    (release/'on-boot').write_text(adapt('on-boot'))
    (release/'local/summary.service').write_text(adapt('local.service').replace('@APP@','summary'))
    (release/'local/summary.py').write_bytes((ROOT/'examples/summary.py').read_bytes())
    refresh_manifest(release,['manage','open','on-boot','components','architecture','versions','local/summary.service','local/summary.py'])
    (source/'firmware').write_text('7.1.3')
    src=data/'current/manage'
    def ctl(*args,check=True):
        return run('systemctl',*args,check=check)
    def finished():
        for _ in range(120):
            state=ctl('show',service,'-p','ActiveState','--value').stdout.strip()
            if state=='inactive':
                assert ctl('show',service,'-p','Result','--value').stdout.strip()=='success'
                return
            if state=='failed':break
            time.sleep(.2)
        raise RuntimeError('Recovery failed or timed out')
    run('mkdir','-m','700',data)
    try:
        run('mkdir','-m','700',local_bin)
        run('cp','-R',source/'rel.test',source/'apps',source/'current',source/'owner',source/'enabled',source/'firmware',data)
        run('chmod','700',src)
        run(src,'recover')
        finished()
        assert run(shortcut).stdout.strip()=='offline-test'
        ctl('is-active',timer,app)
        pid=ctl('show',app,'-p','MainPID','--value').stdout
        ctl('start',service)
        finished()
        assert ctl('show',app,'-p','MainPID','--value').stdout==pid
        # Simulate a firmware image dropping an app unit, plus delayed /data.
        run('unlink',shortcut)
        ctl('disable','--runtime','--now',app)
        run('rm','--',units/app)
        ctl('daemon-reload')
        detached=data.with_name(data.name+'-detached')
        run('mv',data,detached)
        try:
            ctl('start',service)
            assert not (units/app).exists() and not data.exists()
        finally:
            run('mv',detached,data)
        run('mv',data/'enabled',data/'disabled')
        ctl('start',service)
        assert not (units/app).exists()
        run('mv',data/'disabled',data/'enabled')
        run('sed','-i','s/7.1.3/8.0.0/',data/'firmware')
        ctl('start',service)
        finished()
        ctl('is-active',app,timer)
        assert run(shortcut).stdout.strip()=='offline-test'
        assert ctl('show',app,'-p','MainPID','--value').stdout!=pid
        assert run('cat',data/'apps/summary.json').stdout=='{"interval":"60"}'
        run(src,'purge')
        assert run('test','-L',shortcut,check=False).returncode==1
        assert not data.exists() and all(not (units/n).exists() for n in (app,timer,service))
        print('Actual systemd · offline recovery, app restart, firmware drift and uninstall passed')
    except BaseException:
        print(run('journalctl','--no-pager','-u',app,'-u',service,'-n','25','-o','cat').stdout)
        raise
    finally:
        for unit in (timer,service,app):
            ctl('disable','--runtime','--now',unit,check=False)
            run('rm','-f','--',units/unit)
        ctl('daemon-reload')
        if data.exists():run('rm','-r','--',data)
        if local_bin.exists():run('rm','-r','--',local_bin)


if __name__=='__main__':
    if (sys.platform!='linux' or os.getuid()==0 or os.getenv('GITHUB_ACTIONS')!='true'
            or os.getenv('RUNNER_ENVIRONMENT')!='github-hosted'):
        sys.exit('Only disposable GitHub runners are supported.')
    try:
        with tempfile.TemporaryDirectory() as tmp:
            test(Path(tmp))
    except sp.CalledProcessError as e:
        sys.exit(f'{e.cmd} · {e.stdout} · {e.stderr}')
