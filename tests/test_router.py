"""Native installation and update tests without privileges or networking."""
import contextlib,hashlib,io,json,os,shutil,ssl,subprocess as sp,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
import command,router,ucg
from gateway import updates as up
from test_options import facts

class Native(unittest.TestCase):
    def setUp(self):
        c=contextlib.redirect_stdout(io.StringIO())
        c.__enter__();self.out=c
        self.addCleanup(c.__exit__,None,None,None)
    def test_select_known_ssh_origin(self):
        with patch.object(router.w,'ask') as ask:
            self.assertEqual(router.select_admin(facts()),'10.24.0.1')
            ask.assert_not_called()
    def test_debug_does_not_assume_client(self):
        before=facts()
        before.peer=''
        with patch.object(router.w,'ask') as ask:
            self.assertEqual(router.select_admin(before),'10.24.0.1')
            ask.assert_not_called()
            self.assertEqual(before.peer,'')
    def test_guest_cannot_be_primary(self):
        before=facts();before.peer='172.30.0.18'
        self.assertEqual(router.select_admin(before),'10.24.0.1')
    def test_network_change_keeps_primary_unchecked(self):
        with tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)),patch.object(ucg,'execute') as cmd:
            base=Path(d)
            (base/'address').write_text('10.24.0.1/23')
            (base/'extra-lans').write_text('172.30.0.17/28')
            (base/'lan.json').write_text(json.dumps([dict(addr='10.24.0.1/23',src='10.24.0.0/23',
                                                       dev='br0',zone='UBIOS_LAN_LOCAL_USER')]))
            with patch('builtins.input',side_effect=['2','cancel']):router.edit_dns()
            cmd.assert_not_called()
            with patch('builtins.input',side_effect=['2','1']):router.edit_dns()
            self.assertEqual(cmd.call_args.args[1],'edit-dns')
            self.assertEqual(cmd.call_args.args[2][1:],('172.30.0.17/28=172.30.0.16/28',))

    def test_local_network_editor_with_remote_filter(self):
        rows=[dict(addr=addr,src=src,dev=dev,zone='UBIOS_LAN_LOCAL_USER') for addr,src,dev in
              [('10.24.0.1/23','10.24.0.0/23','br0'),('10.24.2.1/24','10.24.2.0/24','br2')]]
        raw=json.dumps(rows).encode()
        with tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)), \
                patch.object(router.w,'maintenance_choice',return_value=('Change DNS networks','edit-dns','')):
            base=Path(d)
            (base/'current').mkdir()
            (base/'current/manage').write_bytes((ucg.GATEWAY/'manage').read_bytes())
            (base/'enabled').touch()
            (base/'address').write_text(rows[0]['addr'])
            (base/'extra-lans').write_text(rows[1]['addr'])
            (base/'lan.json').write_bytes(raw)
            (base/'tsdns.json').write_text('unchanged')
            for failure,message in [(None,'Local DNS networks updated'),
                                    (sp.CalledProcessError(1,['manage']),'Status and diagnostics'),
                                    (ValueError('Selection changed'),'Selection changed')]:
                with self.subTest(message=message),contextlib.redirect_stdout(io.StringIO()) as out, \
                        patch('builtins.input',side_effect=['1','1']),patch.object(ucg,'execute',side_effect=failure) as cmd:
                    run=Mock()
                    result=router.maintenance(run,facts(),'10.24.0.1',False)
                    self.assertEqual(result,'again')
                    with patch.object(router.w,'continue_menu',return_value=True):
                        self.assertTrue(router.w.return_to_catalog(result))
                    cmd.assert_called_once_with([],'edit-dns',(hashlib.sha256(raw).hexdigest(),'10.24.0.1/23=10.24.0.0/23'))
                    run.assert_not_called()
                    self.assertIn('UniFi DNS',out.getvalue())
                    self.assertIn(message,' '.join(out.getvalue().split()))
                    self.assertNotIn('Tailscale',out.getvalue())
                    self.assertEqual((base/'tsdns.json').read_text(),'unchanged')

    def test_new_menu_warns_before_old_manager_can_touch_remote_filter(self):
        with tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)),patch.object(ucg,'execute') as cmd:
            base=Path(d)
            (base/'current').mkdir()
            (base/'current/manage').write_text('edit-dns) lock;')
            for file in ('enabled','tsdns.json','lan.json'):(base/file).touch()
            for action in ('dns-off','edit-dns'):
                with self.subTest(action=action),contextlib.redirect_stdout(io.StringIO()) as out, \
                        patch.object(router.w,'maintenance_choice',return_value=('DNS',action,'')):
                    run=Mock()
                    self.assertEqual(router.maintenance(run,facts(),'10.24.0.1',False),'again')
                    self.assertIn('Update and keep selected apps and data',out.getvalue())
                    cmd.assert_not_called()
                    run.assert_not_called()

    def test_resume_exact_dns_selection(self):
        primary=dict(addr='10.24.0.1/23',src='10.24.1.14/32',dev='br0',zone='UBIOS_LAN_LOCAL_USER')
        guest=dict(addr='172.30.0.17/28',src='172.30.0.16/28',dev='br4',zone='UBIOS_GUEST_LOCAL_USER')
        for rows,expected in [
                ([primary],['10.24.0.1/23=10.24.1.14/32']),
                ([guest],['172.30.0.17/28=172.30.0.16/28']),
                ([dict(r,target='10.24.0.1') for r in (primary,guest)],
                 ['--shared-listener','10.24.0.1/23=10.24.1.14/32','172.30.0.17/28=172.30.0.16/28'])]:
            with self.subTest(rows=rows),tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)), \
                    patch.object(ucg,'execute') as preview,patch.object(router,'apply_dns') as apply:
                (Path(d)/'address').write_text(primary['addr'])
                (Path(d)/'extra-lans').write_text(guest['addr'])
                paused=Path(d)/'lan-paused.json'
                paused.write_text(json.dumps(rows))
                before,run=facts(),Mock()
                with patch('builtins.input',side_effect=['','1']):
                    router.reenable(before,run)
                    preview.assert_called_once_with([],'lan-preview',expected)
                    apply.assert_not_called()
                    router.reenable(before,run)
                    apply.assert_called_once_with(expected,before,run)
                self.assertEqual(json.loads(paused.read_text()),rows)

    def test_invalid_saved_selection_never_falls_back_to_all(self):
        with tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)),patch.object(ucg,'execute') as cmd:
            base=Path(d)
            (base/'address').write_text('10.24.0.1/23')
            saved=base/'lan-paused.json'
            row=dict(addr='10.24.0.1/23',src='10.24.0.0/23',dev='br0',zone='UBIOS_LAN_LOCAL_USER')
            for value in ('','[]',json.dumps([dict(row,dev='br9')]),json.dumps([dict(row,zone='UBIOS_GUEST_LOCAL_USER')])):
                saved.write_text(value)
                with self.assertRaises(ValueError):router.reenable(facts(),Mock())
            saved.unlink()
            saved.symlink_to(base/'missing')
            with self.assertRaises(ValueError):router.reenable(facts(),Mock())
            cmd.assert_not_called()

    def test_legacy_reenable_requires_a_choice(self):
        with tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)),patch.object(ucg,'execute') as cmd:
            (Path(d)/'address').write_text('10.24.0.1/23')
            (Path(d)/'extra-lans').write_text('172.30.0.17/28')
            with patch('builtins.input',side_effect=['','q','2','2']):
                router.reenable(facts(),Mock())
                cmd.assert_not_called()
                router.reenable(facts(),Mock())
                cmd.assert_called_once_with([],'lan-preview',['172.30.0.17/28=172.30.0.16/28'])

    def test_local_service_has_no_rules_to_remove(self):
        with tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)),patch.object(router.w,'maintenance'):
            state=facts()
            state.panel_access=True
            (Path(d)/'tsdns.json').touch()
            router.maintenance(Mock(),state,'10.24.0.1',False)
            self.assertEqual([x[1] for x in router.w.adguard_actions(state,False)],['dashboard','panel-access'])
            (Path(d)/'scope').touch()
            router.maintenance(Mock(),state,'10.24.0.1',False)
            self.assertIn('dns-off',[x[1] for x in router.w.adguard_actions(state,False)])

    def test_delete_requires_explicit_selection(self):
        f=facts()
        f.remove_one=True
        for action in ['remove-app','purge']:
            for answer in ['','yes','delete','DELETE','2','1']:
                run=Mock()
                with patch.object(router.w,'maintenance_choice',return_value=('Delete',action,'adguard')), \
                     patch('builtins.input',side_effect=[answer]), \
                     patch.object(ucg,'execute') as cmd:
                    router.w.maintenance([],run,f,'10.24.0.1')
                    self.assertEqual(cmd.called,action=='remove-app' and answer=='1')
                    self.assertEqual(run.called,action=='purge' and answer=='1')

    def test_local_transport(self):
        self.assertEqual(ucg.transport([],['echo','a b']),['echo','a b'])
        self.assertEqual(ucg.transport(['ssh','example'],['echo','a b']),['ssh','example',"echo 'a b'"])
        with self.assertRaises(ValueError):ucg.transport(None,['example'])
    def test_no_password_in_maintenance(self):
        with tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)),patch('builtins.print') as output:
            (Path(d)/'panel.conf').write_text('10.24.0.1/23 10.24.1.43/32')
            (Path(d)/'ports.conf').write_text('1053 13000 13443')
            router.panel_details('EPHEMERAL')
            self.assertEqual(str(output.call_args_list).count('EPHEMERAL'),1)
            output.reset_mock()
            router.panel_details()
            self.assertIn('https://10.24.0.1:13443/',str(output.call_args_list))
            self.assertNotIn('EPHEMERAL',str(output.call_args_list))
            self.assertNotIn('admin',str(output.call_args_list))
    def test_automatic_secret(self):
        with patch.object(ucg,'generated_password','random-local-password'),patch.object(ucg.os.path,'isfile',return_value=False), \
             patch.object(sys,'platform','linux'),patch.object(ucg,'linux_bcrypt',return_value='OK') as encrypt:
            self.assertEqual(ucg.credentials(False),'OK')
            encrypt.assert_called_once_with('random-local-password')
    def test_cancel_native(self):
        before=facts();before.existing=False
        with tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)/'state'), \
          patch.object(ucg,'execute',return_value=before),patch.object(ucg,'main') as cli,patch('builtins.input',side_effect=['2','','no']):
            router.wizard()
            self.assertEqual([x.args[0][-1] for x in cli.call_args_list],['plan'])
    def test_status_returns_to_main_menu_then_exit(self):
        with tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)), \
                patch.object(ucg,'execute',return_value=facts()) as query, \
                patch.object(router.w,'wizard_status') as status, \
                patch.object(router.w,'continue_menu',return_value=True) as resume, \
                patch.object(router.w.selector,'catalog',side_effect=[':status',':exit']):
            (Path(d)/'current').mkdir()
            (Path(d)/'current/open').touch()
            router.session(False,False)
            resume.assert_called_once()
            status.assert_called_once()
            self.assertEqual(query.call_count,2)

    def test_saved_installation_is_not_shown_as_active(self):
        state=ucg.Facts.parse('UCG_ARCH=arm64\nUCG_OS=6.0.19\nUCG_NETWORK=11.1.61\n'
                              'UCG_EXISTS=1\nUCG_APPS=both\nUCG_BUSY=53\nUCG_SAVED_ONLY=1\n')
        self.assertTrue(state.saved_only)
        for key in ('adguard','tailscale'):
            self.assertEqual([x[1] for x in router.w.app_actions(key,state,False)],['repair','purge'])
        with patch('builtins.input',side_effect=['1','3','q']),contextlib.redirect_stdout(io.StringIO()) as result:
            self.assertEqual(router.w.maintenance_choice(state,True,False)[1],'exit')
        text=result.getvalue()
        self.assertIn('Saved data',text)
        self.assertNotIn('Installed',text)
        self.assertNotIn('Change dashboard access',text)
        self.assertIn('Restore saved apps and settings',text)

    def test_no_implicit_update(self):
        before=facts();before.updates=True
        go=Mock()
        with patch('builtins.input',side_effect=[str(len(ucg.REGISTRY.keys)+2)]):router.w.maintenance([],go,before,'10.24.0.1',True)
        go.assert_called_once_with('status')
    def test_restart_notice_before_confirmation(self):
        for key, word in [('2', 'REPAIR'), ('3', 'UPDATE'), ('4', 'ROLLBACK')]:
            with self.subTest(word=word):
                go = Mock()
                output = io.StringIO()

                def pick(title,labels,**kw):
                    group,action={'UPDATE':('Updates','Update and keep'), 'ROLLBACK':('Advanced','Roll back'),
                                  'REPAIR':('Advanced','Repair')}[word]
                    self.assertEqual(title,group)
                    prefix=action
                    return next(i for i,label in enumerate(labels,1) if label.startswith(prefix))

                def cancel(prompt):
                    self.assertIn('1  '+('Roll back' if word=='ROLLBACK' else word.title()),output.getvalue())
                    self.assertIn('2  Cancel',output.getvalue())
                    self.assertIn('Services may restart', output.getvalue())
                    return 'no'

                with contextlib.redirect_stdout(output), patch.object(router.w, 'choice', side_effect=pick), \
                     patch.object(router.w.selector,'catalog',return_value=':updates' if word=='UPDATE' else ':advanced'), patch('builtins.input', side_effect=cancel):
                    router.w.maintenance([], go, facts(), '10.24.0.1')
                go.assert_not_called()

    def test_automatic_link_validation(self):
        url='https://release-assets.githubusercontent.com/asset?exp=1&sig=a%2Bb'
        line=command.command(url,'a'*64)
        self.assertEqual(line.count('\n'),0)
        self.assertIn('sha256sum',line)
        self.assertNotIn('Bearer',line)
        self.assertEqual(sp.run(['bash','-n','-c',line]).returncode,0)
        self.assertEqual(sp.run(['sh','-n','-c',line]).returncode,0)
        for bad in [url.replace('https','http'),url.replace('githubusercontent','incorrect'),url+"'",
                    url+'$(echo 1)',url+'\n',url.split('?')[0]]:
            with self.assertRaises(ValueError):command.command(bad,'f'*64)
        with self.assertRaises(ValueError):command.command(url,'unknown')

class RemovalNavigation(unittest.TestCase):
    """Run the actual catalog against a disposable installation on disk."""
    def setUp(self):
        stack=contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.out=stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.base=Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.state=self.base/'managed'
        self.ui=self.state/'current/ui'
        self.ui.mkdir(parents=True)
        (self.ui/'install.sh').write_bytes(b'# verified test launcher')
        up.refresh_manifest(self.ui.parent,['ui/install.sh'])
        (self.state/'current/open').touch()
        (self.state/'current/manage').write_text('remove-app) lock;')
        (self.state/'enabled').touch()
        self.site=facts()
        self.site.apps='adguard'
        self.site.panel_access=True
        self.site.can_add=True
        stack.enter_context(patch.object(router,'D',self.state))
        stack.enter_context(patch.object(ucg,'execute',side_effect=self.execute))
        self.run=stack.enter_context(patch.object(ucg,'main',side_effect=self.remove))
        self.resume=stack.enter_context(patch.object(router.w,'continue_menu',return_value=False))
        self.download=stack.enter_context(patch.object(router.sp,'run',side_effect=AssertionError('unexpected download')))
        stack.callback(os.chdir,Path.cwd())

    def execute(self,ssh,action,args,**kwargs):
        if action=='remove-app':
            self.assertEqual(args,('adguard','both'))
            self.site.apps='tailscale'
        else:self.assertEqual(action,'doctor')
        return self.site

    def remove(self,argv,connection):
        self.assertEqual(argv[4:],['purge','--confirm','DELETE'])
        shutil.rmtree(self.state)
        self.site.existing=False

    def play(self,answers,installed=False,**kwargs):
        if installed:
            os.chdir(self.state)
        with patch.object(ucg,'ROOT',self.ui if installed else ucg.ROOT), \
             patch('builtins.input',side_effect=answers) as prompt:
            router.session(installed,False,**kwargs)
            self.assertEqual(prompt.call_count,len(answers))

    def test_last_app_returns_to_catalog_until_quit(self):
        self.play(['1','3','1','q'])
        self.assertFalse(self.state.exists())
        self.run.assert_called_once()
        self.resume.assert_not_called()
        empty=self.out.getvalue().split('All apps and the manager were removed.')[-1]
        self.assertIn('Choose one app',empty)
        self.assertEqual(empty.count('Available'),len(ucg.REGISTRY.keys))
        self.assertNotIn('Installed',empty)

    def test_local_shortcut_survives_deleting_its_own_directory(self):
        self.site.apps='tailscale'
        self.play(['2','3','1','q'],True)
        self.assertFalse(self.ui.exists())
        self.assertEqual(Path.cwd(),self.base)
        self.download.assert_not_called()
        self.resume.assert_not_called()

    def populate_menu(self):
        for name in ucg.menu_files():
            path=self.ui/name
            path.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ucg.ROOT/name,path)
        for name in (*ucg.CORE_FILES,'open'):
            shutil.copyfile(ucg.GATEWAY/name,self.ui.parent/name)
        (self.ui.parent/'private-data').write_text('must stay out')
        up.refresh_manifest(self.ui.parent,[*('ui/'+key for key in ucg.menu_files()),
                                             *ucg.CORE_FILES,'open','private-data'])

    def test_reinstall_preview_without_falling_back_to_public_release(self):
        self.populate_menu()
        directories=[]
        def start(cmd):
            self.assertFalse(self.state.exists())
            self.assertEqual(cmd[:2],[sys.executable,'-EsB'])
            self.assertEqual(cmd[3:],['--new','movistar'])
            directory=Path(cmd[2]).parent
            directories.append(directory)
            expected=set(ucg.menu_files())|{'gateway/'+f for f in (*ucg.CORE_FILES,'open')}
            self.assertEqual({str(f.relative_to(directory)) for f in directory.rglob('*') if f.is_file()},expected)
            return sp.CompletedProcess(cmd,0)
        self.download.side_effect=start
        self.play(['1','3','1','3'],True)
        self.assertEqual(len(directories),1)
        self.assertFalse(directories[0].exists())

    def test_changed_menu_file_stops_before_purge(self):
        self.populate_menu()
        (self.ui/'gateway/movistar.py').write_text('modified')
        with self.assertRaisesRegex(ValueError,'Unverified'):
            self.play(['1','3','1'],True)
        self.run.assert_not_called()
        self.assertTrue(self.state.exists())

    def test_saved_data_purge_allows_reselection_and_cleans_up_launcher(self):
        self.site.saved_only=True
        paths=[]
        def start(cmd):
            self.assertFalse(self.state.exists())
            self.assertEqual(cmd[0],'bash')
            self.assertEqual(cmd[2:],['--new','adguard'])
            paths.append(Path(cmd[1]))
            self.assertEqual(paths[-1].read_bytes(),b'# verified test launcher')
            return sp.CompletedProcess(cmd,0)
        self.download.side_effect=start
        self.play(['1','2','1','1'],True)
        self.assertEqual(len(paths),1)
        self.assertFalse(paths[0].exists())

    def test_offline_download_failure_keeps_catalog_open(self):
        self.download.side_effect=lambda cmd:sp.CompletedProcess(cmd,1)
        self.play(['1','3','1','2','q'],True)
        self.assertEqual(self.out.getvalue().count('Choose one app'),2)
        self.assertFalse(self.state.exists())

    def test_removing_one_app_refreshes_remaining_app(self):
        self.site.apps='both'
        self.play(['1','3','1','q'])
        self.assertTrue(self.state.exists())
        self.assertEqual(self.site.apps,'tailscale')
        self.resume.assert_not_called()
        self.assertRegex(self.out.getvalue(),r'Tailscale +Installed')
        self.assertRegex(self.out.getvalue(),r'AdGuard Home +Available')

    def test_cancel_does_not_empty_the_store(self):
        self.play(['1','3','2'])
        self.run.assert_not_called()
        self.assertTrue(self.state.exists())
        self.assertNotIn('were removed',self.out.getvalue())

    def test_failed_or_incomplete_deletion_does_not_report_success(self):
        self.run.side_effect=sp.CalledProcessError(1,['purge'])
        with self.assertRaises(sp.CalledProcessError):self.play(['1','3','1'])
        self.run.side_effect=None
        with self.assertRaisesRegex(ValueError,'still present'):self.play(['1','3','1'])
        self.assertNotIn('were removed',self.out.getvalue())

    def test_new_app_is_used_only_once_and_requires_a_clean_gateway(self):
        with self.assertRaisesRegex(ValueError,'fresh setup'):router.wizard(new='adguard')
        shutil.rmtree(self.state)
        self.site.existing=False
        for invalid in ('both','unknown',''):
            with self.assertRaisesRegex(ValueError,'fresh setup'):router.wizard(new=invalid)
        self.resume.return_value=True
        with patch.object(router.w,'configure',return_value=None) as configure:
            self.play(['q'],new='adguard')
        configure.assert_called_once_with('adguard',self.site,'10.24.0.1',ssh=[])


class ScreenOutput(unittest.TestCase):
    def render(self,lines,**kwargs):
        body=io.StringIO()
        with contextlib.redirect_stdout(body):
            router.w.display_status('\n'.join(lines),**kwargs)
        return body.getvalue()

    def test_only_hide_expected_intermediate_state(self):
        pending=['ucgf-dns.service inactive / disabled',
                 'udp 127.0.0.1:1053','tcp 10.24.0.1%br0:13443']
        alerts=['· Manual app updates','· Manual manager updates',
                'ucgf-dns.service failed / enabled','· HTTPS certificate expires in less than 30 days',
                '· Check DNS over Tailscale. Tunnel verification is pending.']
        self.assertEqual(self.render(pending+alerts,preparing=True).splitlines(),alerts)
        self.assertEqual(self.render(pending+alerts).splitlines(),pending+alerts)

    def test_wizard_reports_real_settings(self):
        ts=dict(state='Stopped',hostname='edge',incoming=True,exit_node=False,subnets=['10.24.0.0/23'],protected=True)
        lans=[dict(dev='br0',addr='10.24.0.1/23',src='10.24.1.34/32',zone='UBIOS_LAN_LOCAL_USER')]
        result=self.render([json.dumps(ts),json.dumps(lans),'UCG_LINK=unknown yes '+'a'*64+' '+'b'*64])
        for text in ['paused · edge','10.24.0.0/23','10.24.1.34/32 → 10.24.0.1',
                     'TCP 8883 · unconfirmed','HTTPS · OK']:
            self.assertIn(text,result)
        self.assertNotIn('UCG_LINK',result)
        self.assertNotIn('connected',result)

    def test_unrecognized_diagnostics_survive(self):
        lines=['[{"missing":"value"}]','{"state":"Running"}','[{','UCG_LINK=unavailable',
               'unexpected alert','[{"dev":"x","src":"y","addr":null,"zone":"z"}]']
        self.assertEqual(self.render(lines,preparing=True).splitlines(),lines)

    def test_status_failure_keeps_output(self):
        body=io.StringIO()
        fail=sp.CompletedProcess(['manage','status'],9,stdout=b'ucgf-dns.service inactive / disabled\n')
        with patch.object(ucg.sp,'run',return_value=fail) as run,contextlib.redirect_stdout(body),self.assertRaises(sp.CalledProcessError) as err:
            router.w.wizard_status([],preparing=True)
        self.assertEqual(err.exception.returncode,9)
        self.assertIn('inactive / disabled',body.getvalue())
        self.assertEqual(run.call_args.args[0],[ucg.REMOTE,'status'])
        self.assertNotIn('stderr',run.call_args.kwargs)

    def test_status_success_displays_summary_only_in_wizard(self):
        body=io.StringIO()
        ok=sp.CompletedProcess(['manage','status'],0,stdout=b'preflight\nucgf-dns.service inactive / disabled\n')
        with patch.object(ucg.sp,'run',return_value=ok) as run,contextlib.redirect_stdout(body):
            router.w.wizard_status(['ssh','example'],preparing=True)
            self.assertEqual(run.call_args.args[0],['ssh','example',ucg.REMOTE+' status'])
            self.assertIn('preflight',body.getvalue())
            self.assertNotIn('inactive',body.getvalue())
            ucg.execute([],'status')
            self.assertNotIn('stdout',run.call_args.kwargs)

    def test_fingerprint_in_final_screen(self):
        with tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)):
            (Path(d)/'panel.conf').write_text('10.24.0.1/23 10.24.1.43/32')
            (Path(d)/'ports.conf').write_text('1053 13000 13443')
            (Path(d)/'tls').mkdir()
            cer=Path(d)/'tls/cert.pem'
            for content in ['broken',ssl.DER_cert_to_PEM_cert(b'test-certificate')]:
                cer.write_text(content)
                out=io.StringIO()
                with contextlib.redirect_stdout(out):router.panel_details('EPHEMERAL')
                self.assertEqual(out.getvalue().count('EPHEMERAL'),1)
                if content=='broken':self.assertIn('Open Status',out.getvalue())
                else:self.assertIn(hashlib.sha256(b'test-certificate').hexdigest().upper(),out.getvalue())


class Vendor(unittest.TestCase):
    def test_interval(self):
        self.assertTrue(up.due(123,{}))
        self.assertFalse(up.due(86449,{'time':50,'ok':True}))
        self.assertTrue(up.due(86450,{'time':50,'ok':True}))
        self.assertTrue(up.due(1024,{'time':5000,'ok':True}))
        self.assertFalse(up.due(3599,{'time':10,'ok':False}))
        self.assertTrue(up.due(3610,{'time':10,'ok':False}))
    def test_stable_releases(self):
        self.assertTrue(up.available('1.2.9','1.2.10'))
        self.assertFalse(up.available('1.2.10','1.2.10'))
        self.assertFalse(up.available('1.2.10','1.2.9'))
        for x in ['v1.4.0','1.2.4-rc1','2.1.0','1.2.03','1.x.2','1.3.2\n','1.3.2/','1.2']:
            with self.assertRaises(ValueError):up.available('1.0.0',x)
    def test_parse_releases(self):
        self.assertEqual(up.versions('UniFi Gateway 1.4.0 · arm64 · Tailscale 1.106.6'),{'tailscale':'1.106.6'})
        self.assertEqual(up.versions('Cloud · arm · AdGuard Home v1.0.3'),{'adguard':'1.0.3'})
    def test_validate_ag_origin(self):
        name='AdGuardHome_linux_arm64.tar.gz'
        asset=dict(name=name,state='uploaded',browser_download_url='https://github.com/AdguardTeam/AdGuardHome/releases/download/v1.0.4/'+name,digest='sha256:'+'1'*64)
        info=dict(assets=[asset],tag_name='v1.0.4',draft=False,prerelease=False)
        with patch.object(up,'get',return_value=json.dumps(info)):
            self.assertEqual(up.metadata('adguard','arm64').release,'1.0.4')
        for change in (dict(assets=[dict(asset,digest=None)]),dict(assets=[dict(asset,browser_download_url='http://invalid.local/')]),
                       dict(draft=True),dict(prerelease=True),dict(assets=[]),dict(assets=[asset,asset])):
            with patch.object(up,'get',return_value=json.dumps(dict(info,**change))),self.assertRaises(ValueError):
                up.metadata('adguard','arm64')
    def test_validate_ts_origin(self):
        obj=dict(TarballsVersion='1.106.6',Tarballs={'amd64':'tailscale_1.106.6_amd64.tgz'})
        with patch.object(up,'get',side_effect=[json.dumps(obj),b'0'*64]):
            self.assertEqual(up.metadata('tailscale','amd64').release,'1.106.6')
        for change in (dict(TarballsVersion='1.107.0'),dict(Tarballs={'amd64':'../other'})):
            with patch.object(up,'get',return_value=json.dumps(dict(obj,**change))),self.assertRaises(ValueError):
                up.metadata('tailscale','amd64')
    def test_untrusted_files(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            for name in ('/srv/data','../key','/test','bad | input','./../other'):
                (base/'SHA256SUMS').write_text('f'*64+'  '+name+'\n')
                with self.assertRaises(ValueError):up.inventory(base)
    def test_bad_digest(self):
        artifact=up.Artifact('tailscale','1.106.6','https://example.invalid','a'*64,{'tailscale':'client'})
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad'
            p.write_bytes(b'wrong')
            with self.assertRaises(ValueError):up.unpack(artifact,'arm64',p,Path(d))
            self.assertFalse((Path(d)/'tailscale').exists())
    def test_units_after_restart(self):
        service=(ucg.GATEWAY/'updates.service').read_text()
        for flag in ('autoupdate','manager-auto'):
            self.assertIn('ConditionPathExists=|/data/ucg-fiber/'+flag,service)
        self.assertIn('ExecCondition=/data/ucg-fiber/current/manage startup updates',service)
        self.assertIn('WantedBy=multi-user.target',service)
        for name in ('adguard','tailscale'):
            self.assertIn('ProtectSystem=strict',(ucg.GATEWAY/(name+'.service')).read_text())

if __name__=='__main__':unittest.main()
