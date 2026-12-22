"""Verify independent app controls without accounts, traffic or gateway access."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import subprocess as sp
import tarfile
import tempfile
import unittest
from unittest.mock import Mock,call,patch

import ucg
import wizard as w
from gateway import ts_options as ts,updates
from test_options import facts,current,prefs
from tools import build_package


class AppBoundaries(unittest.TestCase):
    def test_same_controls_with_or_without_the_other_app(self):
        for key in ('adguard','tailscale'):
            controls=[]
            for profile in (key,'both'):
                state=facts()
                state.apps=profile
                state.edit_dns=state.panel_access=state.ts_options=state.remove_one=True
                actions=w.app_actions(key,state,False)
                controls.append([pair[:2] for pair in actions if pair[1] not in ('purge','remove-app')])
            self.assertEqual(*controls)
            if key=='tailscale':
                self.assertEqual([x[1] for x in controls[0]],['ts-info','ts'])
                self.assertNotIn('dns',str(controls).lower())
            else:
                self.assertNotIn('tailscale',str(controls).lower())

    def test_no_shared_dns_component_in_new_installs_or_additions(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(ucg,'fetch'), \
                patch.object(ucg,'selected_sources',return_value={}):
            dest=Path(tmp)/'bundle.tgz'
            for app,existing in (('adguard',None),('tailscale',None),('both',None),
                                 ('adguard','tailscale'),('tailscale','adguard')):
                with self.subTest(app=app,existing=existing):
                    ucg.package(dest,apps=app,existing=existing)
                    with tarfile.open(dest) as pkg:
                        names=pkg.getnames()
                        self.assertFalse(any('tsdns' in name for name in names))
                        self.assertEqual('dns.service' in names,app!='tailscale')
                        self.assertEqual('lan.py' in names,app!='tailscale')
                        self.assertEqual('tailscale.service' in names,app!='adguard')
                        self.assertEqual('ts_options.py' in names,app!='adguard')

    def test_no_dns_commands_or_preferences(self):
        source=ucg.manager_source().decode()
        self.assertNotIn('--accept-dns',source)
        self.assertNotIn('tsdns-on)',source)
        self.assertNotIn('tsdns-status)',source)
        self.assertNotIn('ucgf-tsdns.service',(ucg.GATEWAY/'tailscale.service').read_text())
        for action in ('tsdns-on','tsdns-off','tsdns-status'):
            with self.subTest(action=action),patch('sys.stderr',io.StringIO()), \
                    patch.object(ucg,'execute') as execute,self.assertRaises(SystemExit):
                ucg.main([action])
            execute.assert_not_called()

    def test_boot_policy_leaves_dns_alone(self):
        source=ucg.manager_source().decode().split('\ncase "${1:-}" in\n    trial|exercise|',1)[0]
        script=source+'\nfixture=$1\nstate(){ echo "$fixture"; }\nts(){ echo "$@"; }\nts_policy\n'
        for status in ('Running','NeedsLogin','Stopped','NeedsMachineAuth'):
            result=sp.run(['bash','-c',script,'test',status],text=True,capture_output=True,timeout=5)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('--accept-routes=false',result.stdout)
            self.assertIn('--netfilter-mode=off',result.stdout)
            self.assertIn('--ssh=false',result.stdout)
            self.assertNotIn('dns',result.stdout.lower())

    def test_route_changes_and_resume_ignore_user_dns_preference(self):
        for value in (True,False,None):
            before=prefs(CorpDNS=value)
            if value is None:del before['CorpDNS']
            self.assertEqual(ts.public('Running',before),current())
            for exit_node in ('true','false'):
                with patch.object(ts,'info',return_value=ts.public('Running',before)), \
                        patch.object(ts,'connected'),patch.object(ts,'ts') as go, \
                        patch.object(ts,'wait'),redirect_stdout(io.StringIO()):
                    ts.change('ts-options','10.25.0.0/24',exit_node,'true','example')
                    self.assertIn('--advertise-exit-node='+exit_node,go.call_args.args)
                    self.assertNotIn('dns',str(go.call_args_list).lower())
            with patch.object(ts,'info',return_value=ts.public('Stopped',before)), \
                    patch.object(ts,'ts') as go,patch.object(ts,'wait'),redirect_stdout(io.StringIO()):
                ts.change('ts-resume')
                self.assertEqual(go.call_args_list[0],call('up',timeout=40))

    def test_route_rollback_never_writes_dns(self):
        with patch.object(ts,'info',return_value=current()),patch.object(ts,'ts') as go, \
                patch.object(ts,'wait',side_effect=[ValueError('bad state'),None]):
            with self.assertRaisesRegex(ValueError,'Previous settings restored'):
                ts.change('ts-options','','false','false','new')
            self.assertEqual(go.call_count,2)
            self.assertNotIn('dns',str(go.call_args_list).lower())


class PreviousManager(unittest.TestCase):
    def test_explicit_decision_only_when_old_filter_is_active(self):
        for legacy,answer in ((True,''),(True,'2'),(True,'1'),(False,'1')):
            state=facts()
            state.legacy_filter=legacy
            run=Mock(return_value=state)
            with self.subTest(legacy=legacy,answer=answer),redirect_stdout(io.StringIO()) as view, \
                    patch.object(w,'maintenance_choice',return_value=('Update','update','UPDATE')), \
                    patch('builtins.input',return_value=answer):
                w.maintenance([],run,state,'10.24.0.1')
                self.assertEqual('Remove and update' in view.getvalue(),legacy)
                if answer=='1':
                    action=call('update','--retire-legacy-filter') if legacy else call('update')
                    self.assertEqual(run.call_args_list,[action,call('status'),call('doctor')])
                else:run.assert_not_called()

    def test_removal_waits_for_the_verified_upload(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(ucg.sp,'run') as invoke:
            archive=Path(tmp)/'archive'
            archive.write_bytes(b'local sample')
            for action in ('install','add','update','trial'):
                ucg.upload([],action,archive)
                self.assertNotIn('retire-filter',invoke.call_args.args[0][-1])
            with self.assertRaises(ValueError):ucg.upload([],'install',archive,retire_filter=True)
            ucg.upload([],'update',archive,retire_filter=True)
            command=invoke.call_args.args[0][-1]
            self.assertLess(command.index('sha256sum --quiet -c SHA256SUMS'),command.index("./manage update '' retire-filter"))
        self.assertEqual(sp.run(['bash','-n','-c',command]).returncode,0)

    def test_unattended_update_refuses_live_or_stale_integration(self):
        source=ucg.manager_source().decode().split('\ncase "${1:-}" in\n    trial|exercise|',1)[0]
        self.assertLess(source.index('        check_legacy_filter "'),source.index('        baseline=$(connectivity)',source.index('deploy() {')))
        with tempfile.TemporaryDirectory() as tmp:
            check=source+'\nD=$1\nUNITS=$1\ncheck_legacy_filter ""\n'
            for name in ('tsdns.json','ucgf-tsdns.service'):
                f=Path(tmp)/name
                f.write_text('keep')
                result=sp.run(['bash','-c',check,'test',tmp],capture_output=True,timeout=5)
                self.assertNotEqual(result.returncode,0)
                self.assertEqual(f.read_text(),'keep')
                f.unlink()
            sp.run(['bash','-c',check,'test',tmp],check=True,timeout=5)

    def test_confirmed_legacy_cleanup_does_not_run_the_old_node_policy(self):
        source=ucg.manager_source().decode().split('\ncase "${1:-}" in\n    trial|exercise|',1)[0]
        check=source+r"""
D=$1
UNITS=$D/units
C=$D/current
if [[ $(uname) == Darwin ]];then sha256sum(){ shasum -a 256 "$@"; };fi
systemctl(){ echo "$*" >>"$D/log"; }
ts(){ exit 88; }
check_legacy_filter retire-filter
"""
        for mode in ('ok','tampered','bad-service','bad-node','unverified','symlink','interrupted'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as tmp:
                d=Path(tmp)
                units,current=d/'units',d/'current'
                units.mkdir()
                current.mkdir()
                signature='# ucg-fiber-tools v1\n'
                helper="""from pathlib import Path
import sys
if sys.argv[1]=='unit':print('# ucg-fiber-tools v1\\nold',end='')
elif sys.argv[1]=='clear':Path(__file__).with_name('cleared').touch()
else:sys.exit(1)
"""
                (current/'tsdns.py').write_text(helper)
                (current/'tsdns.service').write_text(signature+'old filter')
                (current/'tailscale.service').write_text(signature+'standard')
                updates.refresh_manifest(current,['tailscale.service','tsdns.service','tsdns.py'] if mode!='unverified' else ['tailscale.service'])
                node=units/'ucgf-tailscale.service'
                node.write_text(signature+('other' if mode=='bad-node' else 'standard' if mode=='interrupted' else 'old'))
                service=units/'ucgf-tsdns.service'
                service.write_text(signature+('changed' if mode=='bad-service' else 'old filter'))
                if mode=='tampered':(current/'tsdns.py').write_text('raise RuntimeError')
                (d/'lan.json').write_text('local')
                (d/'tailscaled.state').write_text('preserved')
                config=d/'tsdns.json'
                if mode=='symlink':config.symlink_to(d/'lan.json')
                else:config.write_text('configured')
                result=sp.run(['bash','-c',check,'test',tmp],capture_output=True,timeout=10,text=True)
                ok=mode in ('ok','interrupted')
                self.assertEqual(result.returncode==0,ok,result.stderr)
                self.assertEqual((d/'lan.json').read_text(),'local')
                self.assertEqual((d/'tailscaled.state').read_text(),'preserved')
                self.assertEqual(config.exists(),not ok)
                self.assertEqual(service.exists(),not ok)
                self.assertEqual((current/'cleared').exists(),ok)
                if ok:
                    self.assertEqual(node.read_bytes(),(current/'tailscale.service').read_bytes())
                    self.assertEqual((d/'log').read_text().splitlines(),
                                     ['--quiet disable --now ucgf-tsdns.service','daemon-reload'])
                else:self.assertFalse((d/'log').exists())


    def test_old_updater_stages_inert_markers_then_drops_them(self):
        _,files=build_package.collect(build_package.ROOT)
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            names=['manage','versions','architecture']
            for name in names:(base/name).write_text('test')
            for name in updates.RETIRED_FILES:
                marker=files['gateway/'+name]
                self.assertTrue(marker.startswith(b'# ') and len(marker.splitlines())==1)
                (base/name).write_bytes(marker)
            updates.refresh_manifest(base,names+sorted(updates.RETIRED_FILES))
            updates.drop_retired_files(base)
            self.assertEqual(updates.inventory(base),names)
            for name in updates.RETIRED_FILES:self.assertFalse((base/name).exists())
            updates.drop_retired_files(base)

    def test_unrecognized_old_payload_cannot_be_removed(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            names=['manage','versions','architecture',*updates.RETIRED_FILES]
            for name in names:(base/name).write_text('unrecognized')
            updates.refresh_manifest(base,names)
            with self.assertRaises(ValueError):updates.drop_retired_files(base)
            self.assertEqual(updates.inventory(base),names)
