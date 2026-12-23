"""Wizard walkthrough with invalid inputs and local test packages."""
import contextlib
import hashlib
import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock, MagicMock, call

import wizard as w
import router
import ucg
from test_options import facts, HOST


class Interactive(unittest.TestCase):
    def setUp(self):
        self.log=io.StringIO()
        redirect=contextlib.redirect_stdout(self.log)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__,None,None,None)

    def test_debug_picks_management_without_input(self):
        f=facts()
        f.peer=''
        with patch('builtins.input') as prompt:
            self.assertEqual(router.select_admin(f),HOST)
        prompt.assert_not_called()
        self.assertEqual(f.peer,'')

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
        with patch('builtins.input') as prompt, self.assertRaisesRegex(ValueError,'management'):
            router.select_admin(f)
        prompt.assert_not_called()

    def test_duplicate_networks_and_missing_main(self):
        f=facts()
        with patch('builtins.input',side_effect=['3','2','1,1','1,0','1, 2','']):
            opts,scopes=w.adguard_settings(f,HOST)
        self.assertEqual(len(scopes),2)
        self.assertIn('172.30.0.17/28',opts)
        self.assertEqual(self.log.getvalue().count('Try again'),3)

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
        self.assertEqual(self.log.getvalue().count('Open the private link'),1)

    def test_bad_advanced_input_does_not_imply_approval(self):
        runner=Mock()
        with patch('builtins.input',side_effect=['3','Bad','node','2','2','1,1','x','1','2','no']):
            w.tailscale(runner,facts(),HOST)
        runner.assert_not_called()

    def test_recover_labels_and_tailnet_only(self):
        f=facts()
        f.apps='tailscale'
        runner=Mock()
        with patch('builtins.input',side_effect=['3','Bad','node','2','2','1,1','1','1','1']):
            w.tailscale(runner,f,HOST)
        self.assertEqual(runner.call_args_list,[
            call('login','--hostname','node'),
            call('ts-options','--hostname','node','--allow-incoming','--subnet','10.24.0.0/23')])
        self.assertNotIn('Tailscale DNS with AdGuard',self.log.getvalue())

    def test_eof_and_interrupt_while_retrying(self):
        for exc in (EOFError,KeyboardInterrupt):
            with patch('builtins.input',side_effect=['?bad',exc]),self.assertRaises(exc):
                w.node_name('gateway')

    def test_install_sets_schedule_before_optional_dns_setup(self):
        f=facts()
        f.existing=False
        actions=[]
        def execute(argv,connection):
            actions.append(argv[4])
            return f
        def fail(*args):
            self.assertIn('install',actions)
            self.assertNotIn('updates-on',actions)
            self.assertNotIn('manager-on',actions)
            raise ValueError('bad upstream')
        with tempfile.TemporaryDirectory() as d,patch.object(router,'D',Path(d)/'state'), \
          patch.object(ucg,'execute',return_value=f),patch.object(ucg,'main',side_effect=execute), \
          patch('builtins.input',side_effect=['1','2','1']),patch.object(router,'apply_dns',side_effect=fail), \
          self.assertRaisesRegex(ValueError,'bad upstream'):
            router.wizard()
        self.assertIsNone(ucg.generated_password)
        self.assertIn('Automatic updates · On for apps and manager',self.log.getvalue())
        self.assertNotIn('Installation complete',self.log.getvalue())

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
              patch('builtins.input',side_effect=['1','2','1']),self.assertRaisesRegex(ValueError,'install conflict'):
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


class LocalPerformance(unittest.TestCase):
    def test_hash_empty_partial_and_exact_blocks(self):
        from compat import sha256_file
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'binary'
            for size in (0,1,131071,131072,131073,393216,1048587):
                data=b'a'*size
                path.write_bytes(data)
                self.assertEqual(sha256_file(path),hashlib.sha256(data).hexdigest())

    def test_helper_is_streamed_and_validated_before_installation(self):
        from gateway import updates as up
        header=b'\x7fELF\x02\x01'+bytes(12)+b'\xb7\x00'+bytes(44)
        data=header+b'x'*500000
        pin=hashlib.sha256(data).hexdigest()
        class Reader(io.BytesIO):
            def read(self,size=-1):
                if not 0<size<=131072:raise AssertionError(size)
                return super().read(size)
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'ucg-helper'
            for body in (b'',data[:45],data[:-1],data+b'!',data[:-1]+b'y'):
                archive=Mock()
                archive.open.return_value=Reader(body)
                with self.assertRaises(ValueError):
                    up.stage_helper(archive,'helper/ucg-arm64',dest,'arm64',pin)
                self.assertFalse(dest.exists())
            archive.open.return_value=Reader(data)
            with self.assertRaises(ValueError):
                up.stage_helper(archive,'helper/ucg-arm64',dest,'amd64',pin)
            self.assertFalse(dest.exists())
            archive.open.return_value=Reader(data)
            up.stage_helper(archive,'helper/ucg-arm64',dest,'arm64',pin)
            self.assertEqual(dest.read_bytes(),data)
            archive.open.return_value=Reader(data)
            with self.assertRaises(FileExistsError):
                up.stage_helper(archive,'helper/ucg-arm64',dest,'arm64',pin)
            self.assertEqual(dest.read_bytes(),data)

    def test_helper_partial_output_is_deleted_on_io_failure(self):
        from gateway import updates as up
        archive=MagicMock()
        reader=archive.open.return_value.__enter__.return_value
        reader.read.side_effect=[b'\x7fELF\x02\x01'+bytes(12)+b'\xb7\x00'+bytes(44),OSError('read interrupted')]
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'ucg-helper'
            with self.assertRaises(OSError):
                up.stage_helper(archive,'helper/ucg-arm64',dest,'arm64','0'*64)
            self.assertFalse(dest.exists())

    def test_staged_files_match_transfer_and_reject_changes(self):
        def download(args,check):
            Path(args[-2]).write_bytes(b"||sample.test^\n"*12000)
        with tempfile.TemporaryDirectory() as tmp,patch.object(ucg,"fetch"), \
                patch.object(ucg,"selected_sources",return_value={}),contextlib.redirect_stdout(io.StringIO()):
            path=Path(tmp).resolve()
            stage=path/"stage"
            stage.mkdir(mode=0o700)
            local=ucg.LocalPayload(stage)
            archive=path/"pack.tgz"
            with patch.object(ucg.sp,"run",side_effect=download):
                for out in (local,archive):
                    ucg.package(out,b"example",apps="adguard",expected=[1],seed=True)
            with tarfile.open(archive) as src:
                self.assertEqual(set(src.getnames()),set(local.checks))
                for member in src:
                    f=stage/member.name
                    self.assertEqual(f.stat().st_mode & 0o777,member.mode)
                    self.assertEqual(f.read_bytes(),src.extractfile(member).read())
            with patch.object(ucg.sp,"run") as run:
                ucg.upload([],"update",local,retire_filter=True)
                self.assertEqual(run.call_args_list,[
                    call(["sha256sum","--quiet","-c","SHA256SUMS"],cwd=stage,check=True),
                    call(["./manage","update","","retire-filter"],cwd=stage,stdin=ucg.sp.DEVNULL,check=True)])
                run.reset_mock()
                with self.assertRaises(ValueError):ucg.upload(["ssh"],"install",local)
                (stage/"init.yaml").write_bytes(b"changed")
                with self.assertRaises(ValueError):ucg.upload([],"install",local)
                run.assert_not_called()

    def test_seed_validation_works_across_chunk_boundaries(self):
        body=b"||sample.test^\n"*12000
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/"list"
            for data in (b"<HTML>"+body,body+b"\0",body[:1000],b"x"*4096):
                src.write_bytes(data)
                out=Mock()
                with self.assertRaises(ValueError):ucg.add_list(out,"list",src,seed=True)
                out.addfile.assert_not_called()

    def test_update_rejects_late_duplicate_and_removes_only_new_files(self):
        from gateway import updates as up
        body=b"\x7fELF\x02\x01"+b"\0"*12+b"\xb7\0"+b"x"*256789
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            archive=d/"update.tgz"
            out=d/"out"
            out.mkdir()
            (out/"other").write_bytes(b"keep")
            with tarfile.open(archive,"w:gz") as src:
                for name in ("node/cli","node/daemon","./node/cli"):
                    entry=tarfile.TarInfo(name)
                    entry.size=len(body)
                    src.addfile(entry,io.BytesIO(body))
            update=up.Artifact("tailscale","1.0.0","",up.sha(archive),
                               {"tailscale":"node/cli","tailscaled":"node/daemon"})
            with self.assertRaises(ValueError):up.unpack(update,"arm64",archive,out)
            self.assertEqual(list(out.iterdir()),[out/"other"])
            self.assertEqual((out/"other").read_bytes(),b"keep")

    def test_copy_switch_does_not_print_the_temporary_command(self):
        import command
        with patch("sys.argv",["command.py","--copy"]),patch.object(command,"private_asset",return_value=("","")), \
                patch.object(command,"command",return_value="fixture-command"),patch.object(command.sp,"run") as run, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            command.main()
            run.assert_called_once_with(["pbcopy"],input="fixture-command",text=True,check=True)
            self.assertNotIn("fixture-command",output.getvalue())

    def test_streamed_helper_rejects_modified_file(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(ucg,"fetch"), \
                patch.object(ucg,"selected_sources",return_value={}):
            d=Path(tmp).resolve()
            (d/"helper").mkdir()
            with (ucg.ROOT/"helper/ucg-arm64").open("rb") as helper:
                (d/"helper/ucg-arm64").write_bytes(helper.read(64)+b"x"*256789)
            with patch.object(ucg,"ROOT",d),self.assertRaisesRegex(ValueError,"helper checksum"):
                ucg.package(ucg.LocalPayload(d/"stage"),apps="adguard")
