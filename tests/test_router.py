"""Pruebas de instalación nativa y de actualizaciones sin privilegios ni red."""
import contextlib,hashlib,io,json,os,ssl,subprocess as sp,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
import comando,router,ucg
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
        with patch.object(router.w,'ask',side_effect=['1.1.1.1','10.24.0.1','10.24.1.43']):
            self.assertEqual(router.select_admin(before),'10.24.0.1')
            self.assertEqual(before.peer,'10.24.1.43')
    def test_reject_guest(self):
        before=facts();before.peer='172.30.0.18'
        with self.assertRaises(ValueError):router.select_admin(before)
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
          patch.object(ucg,'execute',return_value=before),patch.object(ucg,'main') as cli,patch('builtins.input',side_effect=['2','','','no']):
            router.wizard()
            self.assertEqual([x.args[0][-1] for x in cli.call_args_list],['plan'])
    def test_no_implicit_update(self):
        before=facts();before.updates=True
        go=Mock()
        with patch('builtins.input',side_effect=['1']):router.w.maintenance([],go,before,'10.24.0.1',True)
        go.assert_called_once_with('status')
    def test_restart_notice_before_confirmation(self):
        for key, word in [('2', 'REPARAR'), ('3', 'ACTUALIZAR'), ('4', 'VOLVER')]:
            with self.subTest(word=word):
                go = Mock()
                output = io.StringIO()

                def cancel(prompt):
                    self.assertIn('Para confirmar escribe ' + word, prompt)
                    self.assertIn('Los servicios pueden reiniciarse', output.getvalue())
                    return 'no'

                with contextlib.redirect_stdout(output), patch.object(router.w, 'choice', return_value=int(key)), \
                     patch('builtins.input', side_effect=cancel):
                    router.w.maintenance([], go, facts(), '10.24.0.1')
                go.assert_not_called()

    def test_automatic_link_validation(self):
        url='https://release-assets.githubusercontent.com/asset?exp=1&sig=a%2Bb'
        line=comando.command(url,'a'*64)
        self.assertEqual(line.count('\n'),0)
        self.assertIn('sha256sum',line)
        self.assertNotIn('Bearer',line)
        self.assertEqual(sp.run(['bash','-n','-c',line]).returncode,0)
        self.assertEqual(sp.run(['sh','-n','-c',line]).returncode,0)
        for bad in [url.replace('https','http'),url.replace('githubusercontent','incorrect'),url+"'",
                    url+'$(echo 1)',url+'\n',url.split('?')[0]]:
            with self.assertRaises(ValueError):comando.command(bad,'f'*64)
        with self.assertRaises(ValueError):comando.command(url,'unknown')

class ScreenOutput(unittest.TestCase):
    def render(self,lines,**kwargs):
        body=io.StringIO()
        with contextlib.redirect_stdout(body):
            router.w.display_status('\n'.join(lines),**kwargs)
        return body.getvalue()

    def test_only_hide_expected_intermediate_state(self):
        pending=['ucgf-dns.service inactive / disabled','· Actualizaciones de aplicaciones en modo manual',
                 'udp 127.0.0.1:1053','tcp 10.24.0.1%br0:13443']
        alerts=['ucgf-dns.service failed / enabled','· El certificado HTTPS caduca en menos de 30 días',
                '· Revisa el DNS por Tailscale. La verificación del túnel está pendiente.']
        self.assertEqual(self.render(pending+alerts,preparing=True).splitlines(),alerts)
        self.assertEqual(self.render(pending+alerts).splitlines(),pending+alerts)

    def test_wizard_reports_real_settings(self):
        ts=dict(state='Stopped',hostname='edge',incoming=True,exit_node=False,subnets=['10.24.0.0/23'],protected=True)
        lans=[dict(dev='br0',addr='10.24.0.1/23',src='10.24.1.34/32',zone='UBIOS_LAN_LOCAL_USER')]
        result=self.render([json.dumps(ts),json.dumps(lans),'UCG_LINK=unknown yes '+'a'*64+' '+'b'*64])
        for text in ['en pausa · edge','10.24.0.0/23','10.24.1.34/32 → 10.24.0.1',
                     'TCP 8883 · sin confirmar','HTTPS · correcto']:
            self.assertIn(text,result)
        self.assertNotIn('UCG_LINK',result)
        self.assertNotIn('conectado',result)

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
                if content=='broken':self.assertIn('Revisa Estado',out.getvalue())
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
        self.assertIn('ConditionPathExists=/data/ucg-fiber/autoupdate',service)
        self.assertIn('ExecCondition=/data/ucg-fiber/current/manage startup updates',service)
        self.assertIn('WantedBy=multi-user.target',service)
        for name in ('adguard','tailscale'):
            self.assertIn('ProtectSystem=strict',(ucg.GATEWAY/(name+'.service')).read_text())

if __name__=='__main__':unittest.main()
