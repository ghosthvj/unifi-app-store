"""Exercise version selection in temporary directories without a gateway."""
from itertools import product
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import unittest
from unittest.mock import patch

import ucg


class DNSRecoveryTests(unittest.TestCase):
    def test_move_only_our_previous_remote_dns_dependency(self):
        source=(ucg.GATEWAY/'manage').read_text()
        script=source.split('\ncase "${1:-}" in\n    trial|exercise|',1)[0]+r"""
D=$1
C=$D/current
UNITS=$D/units
ts_dns(){ [[ $1 == unit ]]; cat "$C/tailscale.service"; }
place_ts
place_ts
"""
        for target in ('ours','foreign','missing'):
            with self.subTest(target=target),tempfile.TemporaryDirectory() as d:
                root=Path(d).resolve()
                (root/'tsdns.json').write_text('unchanged')
                current=root/'current'
                current.mkdir()
                for name in ('tailscale.service','tsdns.service','tsdns.py'):
                    (current/name).write_bytes((ucg.GATEWAY/name).read_bytes())
                units=root/'units'
                old=units/'ucgf-dns.service.wants'/'ucgf-tsdns.service'
                old.parent.mkdir(parents=True)
                foreign=root/'custom.service'
                foreign.write_text('custom')
                if target!='missing':
                    old.symlink_to(units/old.name if target=='ours' else foreign)
                result=sp.run(['bash','-c',script,'local',str(root)],capture_output=True,text=True,timeout=10)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual(old.is_symlink(),target=='foreign')
                self.assertEqual(foreign.read_text(),'custom')
                self.assertEqual((root/'tsdns.json').read_text(),'unchanged')
                self.assertEqual((units/old.name).read_bytes(),(current/'tsdns.service').read_bytes())

    def test_dns_off_keeps_only_the_last_active_selection(self):
        source=(ucg.GATEWAY/'manage').read_text()
        script=source.split('\ncase "${1:-}" in\n    trial|exercise|',1)[0]+r"""
D=$1
owned(){ return 0; }
systemctl(){ [[ ${!#} == "$LAN" ]] || exit 81; }
tsdns_off(){ exit 82; }
clear_rules(){ [[ -s $D/lan.json ]]; }
need(){ :; }
check(){ [[ $APPS == adguard ]] || exit 83; }
multi_dns(){ [[ $1 == prepare ]]; cp "$D/lan-paused.json" "$D/lan.json"; }
wait_rules(){ return 0; }
dns_off
dns_off
[[ ! -e $D/lan.json && $(cat "$D/lan-paused.json") == selection ]]
lan_on
[[ $APPS == both ]]
[[ ! -e $D/lan-paused.json && $(cat "$D/lan.json") == selection ]]
dns_off
addition_paths adguard
[[ " ${NEW_FILES[*]} " == *' lan-paused.json '* ]]
"""
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'lan.json').write_text('selection')
            (Path(d)/'lan-paused.json').write_text('obsolete')
            remote=Path(d)/'tsdns.json'
            remote.write_text('remote configuration')
            result=sp.run(['bash','-c',script,'local',d],capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual((Path(d)/'lan-paused.json').read_text(),'selection')
            self.assertEqual(remote.read_text(),'remote configuration')

    def test_edit_preserves_old_state_on_failure(self):
        import hashlib
        source=(ucg.GATEWAY/'manage').read_text()
        script=source.split('\ncase "${1:-}" in\n    trial|exercise|',1)[0]
        self.assertNotIn('    edit-dns) lock;',script)
        script+=r"""
D=$1
if [[ $(uname) == Darwin ]]; then sha256sum(){ shasum -a 256 "$@"; }; fi
MODE=$2
platform(){ :; }
check_units(){ :; }
verify_release(){ :; }
multi_dns(){
 if [[ $1 == replace ]]; then
    [[ $MODE != fail-before ]] || return 33
    printf new > "$D/lan.json"
 fi
}
systemctl(){ [[ ${!#} == "$LAN" ]] || exit 81; echo "$*" >>"$D/log"; }
tsdns_off(){ exit 82; }
ts_dns(){ exit 83; }
clear_rules(){ :; }
wait_rules(){ [[ $MODE != fail-after || $(cat "$D/lan.json") == old ]]; }
edit_dns "$3" test
"""
        for mode,remote in product(('stale','ok','fail-before','fail-after'),(True,False)):
            with self.subTest(mode=mode,remote=remote),tempfile.TemporaryDirectory() as d:
                base=Path(d)
                if remote:(base/'tsdns.json').write_text('remote configuration')
                f=base/'lan.json'
                f.write_text('old')
                (base/'enabled').touch()
                (base/'owner').write_text('# ucg-fiber-tools v1\n')
                digest=hashlib.sha256(f.read_bytes()).hexdigest() if mode!='stale' else 'mismatch'
                result=sp.run(['bash','-c',script,'local',d,mode,digest],
                              capture_output=True,text=True,timeout=10)
                self.assertEqual(result.returncode==0,mode=='ok',result.stderr)
                self.assertEqual(f.read_text(),'new' if mode=='ok' else 'old')
                if remote:self.assertEqual((base/'tsdns.json').read_text(),'remote configuration')
                else:self.assertFalse((base/'tsdns.json').exists())
                if mode.startswith('fail'):
                    self.assertIn('Previous DNS networks restored',result.stdout,result.stderr)
                if mode=='stale':self.assertFalse((base/'log').exists())


class PanelStartupTests(unittest.TestCase):
    def render(self, panel, legacy=False):
        script = (ucg.GATEWAY / 'manage').read_text()
        start = script.index('render_adguard() {')
        body = script[start:script.index('\n}', start) + 2]
        unit = (ucg.GATEWAY / 'adguard.service').read_text()
        if legacy:
            unit = unit.replace('# @PANEL_WANTS@\n', '')
        with tempfile.TemporaryDirectory() as root:
            data = Path(root)
            (data / 'adguard.service').write_text(unit)
            if panel:
                (data / 'panel.conf').write_text('192.168.9.1/24 192.168.9.2/32\n')
            settings = 'set -eu\nC=$1 D=$1 WEB=ucgf-panel HTTP_PORT=13009\n'
            result = sp.check_output(
                ['bash', '-c', settings + body + '\nrender_adguard', 'test', root],
                cwd=root, env={'PATH': '/usr/bin:/bin'}, text=True)
        self.assertNotIn('@PANEL_WANTS@', result)
        self.assertIn('--web-addr 127.0.0.1:13009 ', result)
        return result

    def test_start_web_when_restoring_an_install_with_panel(self):
        unit = self.render(panel=True)
        self.assertIn('Wants=ucgf-panel.socket', unit.split('[Service]', 1)[0].splitlines())

    def test_local_install_does_not_request_web_socket(self):
        self.assertNotIn('ucgf-panel', self.render(panel=False))

    def test_rollback_restores_the_original_unit(self):
        old = (ucg.GATEWAY / 'adguard.service').read_text().replace('# @PANEL_WANTS@\n', '')
        self.assertEqual(self.render(panel=True, legacy=True),
                         old.replace('127.0.0.1:13000', '127.0.0.1:13009'))


class SwitchTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.old='rel.Old12345'
        self.new='rel.New12345'
        self.current=self.root/'current'
        self.slot=self.root/'.next'
        self.current.symlink_to(self.old)
        for rel in (self.old,self.new):
            folder=self.root/rel
            folder.mkdir()
            (folder/'manage').write_text('#!/bin/bash\n# ucg-fiber-tools v1\n')
            (folder/'SHA256SUMS').write_text('test\n')
        program=(ucg.GATEWAY/'manage').read_text()
        functions=program[program.index('check_switch_slot() {'):program.index('verify_release() {')]
        helpers='\n'.join(line for line in program.splitlines() if line.startswith(('die() {','owned() {','SIG=')))
        self.code='set -eu\nD=$1\nC=$D/current\n'+helpers+'\n'+functions

    def switch(self,rel,*,fail=False,wrong_move=False):
        # Linux uses real coreutils. BSD lacks -T. Both cases run the same
        # manager functions and test final paths on an actual filesystem.
        code=self.code
        if sys.platform=='darwin':
            code+="""
ln() { [[ $1 == -sT && ! -e $3 && ! -L $3 ]] || exit 12; command ln -s "$2" "$3"; }
mv() { [[ $1 == -Tf ]] || exit 13; "$PY" -IBc 'import sys,os;os.replace(*sys.argv[1:])' "$2" "$3"; }
"""
        if wrong_move:
            code+='\nmv() { :; }\n'
        r=sp.run(['bash','-c',code+'\nlink_release "$2"\n','test',str(self.root),rel],
                 env={'PATH':'/usr/bin:/bin','PY':sys.executable},cwd=self.root,capture_output=True,text=True)
        self.assertEqual(r.returncode!=0,fail,r.stderr)
        return r

    def test_move(self):
        self.switch(self.new)
        self.assertEqual(os.readlink(self.current),self.new)
        self.assertFalse(self.slot.is_symlink())

    def test_staged_candidate_never_selected_by_repair(self):
        self.slot.symlink_to(self.new)
        self.switch(self.old)
        self.assertEqual(os.readlink(self.current),self.old)
        self.assertEqual(sorted(x.name for x in (self.root/self.new).iterdir()),['SHA256SUMS','manage'])
        self.assertFalse(self.slot.is_symlink())

    def test_another_interruption_during_restore(self):
        self.switch(self.new)
        self.slot.symlink_to(self.old)
        self.switch(self.old)
        self.assertEqual(os.readlink(self.current),self.old)
        self.assertFalse((self.root/self.old/self.old).is_symlink())

    def test_refuse_non_link(self):
        self.slot.write_text('private')
        self.switch(self.new,fail=True)
        self.assertEqual(os.readlink(self.current),self.old)
        self.assertEqual(self.slot.read_text(),'private')

    def test_refuse_unrelated_link(self):
        for target in ('rel.Missing','../rel.Out','current','/','rel.Foreign'):
            with self.subTest(target=target):
                if target=='rel.Foreign':
                    p=self.root/target
                    p.mkdir()
                    (p/'manage').write_text('not ours')
                    (p/'SHA256SUMS').touch()
                self.slot.symlink_to(target)
                self.switch(self.new,fail=True)
                self.assertEqual(os.readlink(self.slot),target)
                self.assertEqual(os.readlink(self.current),self.old)
                self.slot.unlink()

    def test_refuse_link_to_directory_in_place_of_release(self):
        (self.root/'rel.Copy').symlink_to(self.new)
        self.switch('rel.Copy',fail=True)
        self.assertEqual(os.readlink(self.current),self.old)

    def test_incomplete_move_is_detected(self):
        self.assertIn('Active release',self.switch(self.new,fail=True,wrong_move=True).stderr)
        self.assertEqual(os.readlink(self.current),self.old)
        self.switch(self.old)
        self.assertFalse(self.slot.is_symlink())

    def test_bundled_repair_does_not_call_previous_manager(self):
        for ssh in ([],['ssh','local-tester']):
            with self.subTest(local=not ssh),patch.object(ucg.sp,'run') as command:
                ucg.execute(ssh,'repair')
                argv=command.call_args.args[0]
                self.assertIn('bash -s -- repair',' '.join(argv))
                original=(ucg.GATEWAY/'manage').read_bytes()
                allowlist=b'LOCAL_KEYS=(' + ' '.join(ucg.REGISTRY.local).encode('ascii') + b')'
                self.assertEqual(command.call_args.kwargs['input'],original.replace(b'LOCAL_KEYS=()',allowlist))
                self.assertTrue(command.call_args.kwargs['check'])
