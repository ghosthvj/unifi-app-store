"""Recorrido del asistente con entradas erróneas y paquetes de prueba locales."""
import contextlib
import hashlib
import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock, call

import instalar as w
import router
import ucg
from test_options import facts, HOST


class Interactive(unittest.TestCase):
    def setUp(self):
        self.log=io.StringIO()
        redirect=contextlib.redirect_stdout(self.log)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__,None,None,None)

    def test_guest_debug_can_correct_it(self):
        f=facts()
        f.peer=''
        with patch('builtins.input',side_effect=['172.30.0.19','10.24.0.20']):
            self.assertEqual(router.select_admin(f),HOST)
        self.assertEqual(f.peer,'10.24.0.20')
        self.assertIn('invitados',self.log.getvalue())

    def test_rollback_follows_current_and_keeps_working_directory(self):
        with tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)), \
          patch.object(ucg,'GATEWAY'),patch.object(router.os,'chdir') as chdir:
            base=Path(d)
            for ver in ['new','old']:
                (base/ver).mkdir()
                (base/ver/'manage').write_text(ver)
            current=base/'current'
            current.symlink_to('new')
            router.installed_paths()
            chdir.assert_called_once_with(base)
            self.assertEqual((ucg.GATEWAY/'manage').read_text(),'new')
            current.unlink()
            current.symlink_to('old')
            (base/'new'/'manage').unlink()
            (base/'new').rmdir()
            self.assertEqual((ucg.GATEWAY/'manage').read_text(),'old')

    def test_only_guest_does_not_loop(self):
        f=facts()
        f.zones.pop('br0')
        with patch('builtins.input') as prompt, self.assertRaisesRegex(ValueError,'gestión'):
            router.select_admin(f)
        prompt.assert_not_called()

    def test_duplicate_networks_and_missing_main(self):
        f=facts()
        with patch('builtins.input',side_effect=['3','2','1,1','1,0','1, 2','']):
            opts,scopes=w.adguard_settings(f,HOST)
        self.assertEqual(len(scopes),2)
        self.assertIn('172.30.0.17/28',opts)
        self.assertEqual(self.log.getvalue().count('Vuelve a intentarlo'),3)

    def test_large_lan_cannot_silently_expand(self):
        f=facts()
        f.addresses={'10.24.0.1/15':['br0']}
        with patch('builtins.input',side_effect=['2','3','1','']):
            _,scopes=w.adguard_settings(f,HOST)
        self.assertEqual(scopes,['10.24.0.1/15=10.24.0.2/32'])

    def test_simple_name_is_validated_before_login(self):
        runner=Mock()
        with patch('builtins.input',side_effect=['2','My GW','-a','abc-','a'*64,'router-test']):
            w.tailscale(runner,facts(),HOST)
        runner.assert_called_once_with('login','--hostname','router-test')
        self.assertEqual(self.log.getvalue().count('Abre el enlace'),1)

    def test_bad_advanced_input_does_not_imply_approval(self):
        runner=Mock()
        with patch('builtins.input',side_effect=['3','Bad','node','2','2','1,1','x','1','2','no']):
            w.tailscale(runner,facts(),HOST)
        runner.assert_not_called()

    def test_recover_labels_and_tailnet_only(self):
        f=facts()
        f.apps='tailscale'
        runner=Mock()
        with patch('builtins.input',side_effect=['3','Bad','node','2','2','1,1','1','1','ANUNCIAR']):
            w.tailscale(runner,f,HOST)
        self.assertEqual(runner.call_args_list,[
            call('login','--hostname','node'),
            call('ts-options','--hostname','node','--allow-incoming','--subnet','10.24.0.0/23')])
        self.assertNotIn('DNS de Tailscale con AdGuard',self.log.getvalue())

    def test_eof_and_interrupt_while_retrying(self):
        for exc in (EOFError,KeyboardInterrupt):
            with patch('builtins.input',side_effect=['?bad',exc]),self.assertRaises(exc):
                w.node_name('gateway')

    def test_daily_still_active_if_dns_fails(self):
        f=facts()
        f.existing=False
        actions=[]
        def execute(argv,connection):
            actions.append(argv[4])
            return f
        def fail(*args):
            self.assertEqual(actions[-1],'updates-on')
            raise ValueError('bad upstream')
        with tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)/'state'), \
          patch.object(ucg,'execute',return_value=f),patch.object(ucg,'main',side_effect=execute), \
          patch('builtins.input',side_effect=['1','','2','','INSTALAR']),patch.object(router,'apply_dns',side_effect=fail), \
          self.assertRaisesRegex(ValueError,'bad upstream'):
            router.wizard()
        self.assertIsNone(ucg.generated_password)
        self.assertNotIn('Instalación finalizada',self.log.getvalue())

    def test_concurrent_install_does_not_print_wrong_password(self):
        f=facts()
        f.existing=False
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)/'state'
            def execute(argv,connection):
                if argv[4]=='install':
                    base.mkdir()
                    (base/'enabled').touch()
                    raise ValueError('install conflict')
                return f
            with patch.object(router,'D',base),patch.object(ucg,'execute',return_value=f), \
              patch.object(ucg,'main',side_effect=execute),patch.object(router,'panel_details') as show, \
              patch('builtins.input',side_effect=['1','','2','','INSTALAR']),self.assertRaisesRegex(ValueError,'install conflict'):
                router.wizard()
            show.assert_called_once_with(None)
            self.assertIsNone(ucg.generated_password)


class Package(unittest.TestCase):
    def bundle(self,base,paths,body):
        source=base/'test.tgz'
        with tarfile.open(source,'w:gz') as t:
            for path in paths:
                item=tarfile.TarInfo(path)
                item.size=len(body)
                t.addfile(item,io.BytesIO(body))
        pin=hashlib.sha256(source.read_bytes()).hexdigest()
        sources={source.name:('https://unused.invalid',pin,{'tailscale':'node/cli','tailscaled':'node/daemon'})}
        with patch.object(ucg,'CACHE',base),patch.object(ucg,'SOURCES',sources),contextlib.redirect_stdout(io.StringIO()):
            ucg.package(base/'out.tgz',apps='tailscale')

    def test_binary_streams(self):
        body=b'\x7fELF\x02\x01'+b'\0'*12+b'\xb7\0'+b'x'*256789
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            self.bundle(base,['./node/daemon','node/cli'],body)
            with tarfile.open(base/'out.tgz') as t:
                manifest=t.extractfile('SHA256SUMS').read().decode()
                for name in ('tailscale','tailscaled'):
                    self.assertEqual(t.extractfile(name).read(),body)
                    self.assertIn(hashlib.sha256(body).hexdigest()+'  '+name+'\n',manifest)
                    self.assertEqual(t.getmember(name).mode,0o700)

    def test_duplicate_missing_or_wrong_executable(self):
        path=['node/cli','node/daemon']
        body=b'\x7fELF\x02\x01'+b'\0'*12+b'\xb7\0'+b'x'*137
        with tempfile.TemporaryDirectory() as d:
            for names,data in [(path+['./node/cli'],body),(path[:1],body),(path,b'?'+body[1:]),(path,body[:23])]:
                with self.subTest(paths=names,length=len(data)),self.assertRaises(ValueError):
                    self.bundle(Path(d),names,data)
