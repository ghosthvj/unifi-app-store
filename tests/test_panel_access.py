"""HTTPS access independent of DNS scope. Lab data."""
import contextlib
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from compat import Facts, lan
import wizard as w
import panel_access as panel
import ucg

REPORT = """UCG_ARCH=arm64
UCG_OS=6.0.19
UCG_NETWORK=11.1.61
UCG_EXISTS=1
UCG_APPS=adguard
UCG_BUSY=53
UCG_LAN=br0 10.73.0.1/24
UCG_LAN=br10 10.73.10.1/24
UCG_LAN=br20 10.73.20.1/24
UCG_ZONE=br0 UBIOS_LAN_LOCAL_USER
UCG_ZONE=br10 UBIOS_CUSTOM1_LOCAL_USER
UCG_ZONE=br20 UBIOS_GUEST_LOCAL_USER
UCG_PEER=10.73.0.2
UCG_PANEL_CLIENT=br0 10.73.0.2
UCG_PANEL_CLIENT=br10 10.73.10.7
UCG_PANEL_CLIENT=br20 10.73.20.7
UCG_PANEL_CLIENT=br10 172.30.0.1
UCG_PANEL_ACCESS=1
"""
A = lan("10.73.0.1/24")
B = lan("10.73.10.1/24")
OLD = "10.73.0.2/32"
NEW = "br0@10.73.0.1/24@10.73.0.0/24,br10@10.73.10.1/24@10.73.10.7/32"
RAW = f"{A} {OLD}\n".encode()


class Access(unittest.TestCase):
    def setUp(self):
        self.f = Facts.parse(REPORT)
        self.out = io.StringIO()
        redirect = contextlib.redirect_stdout(self.out)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None,None,None)

    def test_available(self):
        self.assertEqual(panel.available(self.f),[A,B])
        self.assertEqual(panel.encode(self.f,A,"10.73.0.2"),OLD)
        self.assertEqual(panel.encode(self.f,A,"10.73.0.0/24,10.73.10.7"),NEW)
        self.assertEqual(panel.describe(NEW),"10.73.0.0/24, 10.73.10.7")

    def test_exclude_alias_or_overlap(self):
        for extra in ("UCG_LAN=br10 10.74.0.1/24","UCG_LAN=br70 10.73.10.129/25",
                      "UCG_ZONE=br10 UBIOS_CUSTOM2_LOCAL_USER"):
            self.assertEqual(panel.available(Facts.parse(REPORT+extra)),[A])

    def test_reject_foreign_malformed_and_repeated(self):
        for raw in ("", "0", "3", "1,", "1,1", "1,10.73.0.2", "10.73.0.1", "10.73.10.255",
                    "10.73.20.2", "10.73.10.0", "10.73.10.2/24", "192.168.10.1", "100.80.2.1",
                    "::1", "10.73.0.0/15","10.73.0.2;exit","0.0.0.0/0","10.73.0.2,"*64+"2"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                panel.selection(raw,[A,B])

    def test_all_local_excludes_unknown_and_checks_interfaces(self):
        self.f.addresses['10.99.0.1/24']=['wan0']
        policy=panel.encode(self.f,A,'local')
        self.assertEqual(panel.origins(policy),'10.73.0.0/24,10.73.10.0/24,10.73.20.0/24')
        with patch.object(panel.sp,'check_output',return_value=REPORT):
            self.assertEqual(panel.validate_live(A,policy),'br0')
            with self.assertRaises(ValueError):panel.validate_live(A,policy.replace('br20','wan0'))
        with patch('builtins.input',return_value='all'):
            self.assertEqual(w.panel_prompt(self.f,A,current=OLD),'local')

    def test_detected_devices(self):
        with patch("builtins.input",side_effect=["?", "E3", "1, E2"]):
            result=w.panel_prompt(self.f,A,current=OLD)
        self.assertEqual(result,"10.73.0.0/24,10.73.10.7/32")
        self.assertNotIn("10.73.20.7",self.out.getvalue())
        self.assertNotIn("172.30.0.1",self.out.getvalue())

    def test_dns_independent(self):
        with patch("builtins.input",side_effect=["1","2","1,2"]):
            args,scope=w.adguard_settings(self.f,str(A.ip))
        self.assertIn("10.73.0.0/24,10.73.10.0/24",args)
        self.assertEqual(scope,[str(A)+"="+OLD])
        self.assertIn("Include your device",self.out.getvalue())

    def test_local_dns_with_two_clients(self):
        with patch("builtins.input",side_effect=["4","10.73.0.2,10.73.0.3"]):
            args,scope=w.adguard_settings(self.f,str(A.ip))
        self.assertIn("--local-dns",args)
        self.assertIn("10.73.0.2/32,10.73.0.3/32",args)
        self.assertFalse(scope)

    def test_cli_mixed_plan(self):
        self.f.existing=False
        with patch.object(ucg,"execute",return_value=self.f), patch.object(ucg,"upload") as send:
            ucg.main(["--host",str(A.ip),"plan","--lan","auto","--panel-from","10.73.0.2,10.73.10.0/24"])
            for bad in ["10.73.20.2","10.2.1.15","10.73.0.2,10.73.0.0/24"]:
                with self.assertRaises(ValueError):
                    ucg.main(["--host",str(A.ip),"plan","--lan","auto","--panel-from",bad])
            send.assert_not_called()

    def test_menu(self):
        ssh=["ssh","test"]
        def pick(question,labels,**kw):
            self.assertEqual(question,"AdGuard Home")
            return labels.index("Change dashboard access")+1
        for offline in (False,True):
            with patch.object(w,"choice",side_effect=pick), patch.object(w.sp,"check_output",return_value=RAW), \
                  patch("builtins.input",side_effect=["1","1,E2","APPLY"]),patch.object(ucg,"execute") as execute:
                w.maintenance(ssh,Mock(),self.f,str(A.ip),offline)
                execute.assert_called_once_with(ssh,"panel-set",(hashlib.sha256(RAW).hexdigest(),NEW))

    def test_no_panel_action_for_tailscale_or_previous_version(self):
        for f in (Facts.parse(REPORT.replace("PANEL_ACCESS=1","PANEL_ACCESS=0")),
                  Facts.parse(REPORT.replace("APPS=adguard","APPS=tailscale"))):
            with patch.object(w.selector,"catalog",return_value=f.apps),patch.object(w,"choice",return_value=1) as choose:
                w.maintenance_choice(f,False,False)
                self.assertNotIn("Change dashboard access",choose.call_args.args[1])

    def test_cancel_or_keep(self):
        for answers in ([""],["10.73.0.2"],["1","no"]):
            with patch.object(w.sp,"check_output",return_value=RAW),patch("builtins.input",side_effect=answers), \
                 patch.object(ucg,"execute") as execute:
                w.change_panel([],self.f)
                execute.assert_not_called()

    def test_revalidate_live(self):
        with patch.object(panel.sp,"check_output",return_value=REPORT):
            self.assertEqual(panel.validate_live(A,NEW),"br0")
        for changed in [REPORT.replace("br10","br99"),REPORT.replace("CUSTOM1","GUEST")]:
            with patch.object(panel.sp,"check_output",return_value=changed), self.assertRaises(ValueError):
                panel.validate_live(A,NEW)

    def test_atomic_save_and_revert(self):
        with tempfile.TemporaryDirectory() as td, patch.object(panel,"D",Path(td)), \
                patch.object(panel,"validate_live"), patch.object(panel,"restart") as restart:
            panel.save(A,OLD)
            path=Path(td)/"panel.conf"
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            digest=panel.read_config()[2]
            panel.change(digest,OLD)
            with self.assertRaises(ValueError):panel.change("0"*64,NEW)
            restart.assert_not_called()
            restart.side_effect=[ValueError("test"),None,None]
            with contextlib.redirect_stderr(io.StringIO()),self.assertRaises(ValueError):
                panel.change(digest,NEW)
            self.assertEqual(path.read_bytes(),RAW)
            panel.change(digest,NEW)
            self.assertEqual(panel.read_config()[:2],(A,NEW))
            self.assertEqual(restart.call_count,3)
            self.assertEqual(list(Path(td).iterdir()),[path])

    def test_failed_or_disappearing_launcher_is_not_ready(self):
        for pids,checks in [(['0'],[]),(['42','0'],[True,FileNotFoundError()]),
                            (['42','0'],[False])]:
            with patch.object(panel.sp,'check_output',side_effect=pids), \
                 patch.object(Path,'samefile',side_effect=checks), patch.object(panel.time,'sleep'), \
                 self.assertRaisesRegex(ValueError,'failed to start'):
                panel.wait_ready()
        with patch.object(panel.sp,'check_output',return_value='42'), \
             patch.object(Path,'samefile',side_effect=[True,True]) as check, patch.object(panel.time,'sleep'):
            panel.wait_ready()
            self.assertEqual(check.call_count,2)

    def test_prestart_releases_every_listener_on_permission_failure(self):
        first,second=Mock(),Mock()
        second.setsockopt.side_effect=PermissionError()
        groups=panel.interfaces(A,panel.encode(self.f,A,'local'),'br0')
        with patch.object(panel.socket,'SO_BINDTODEVICE',25,create=True), \
             patch.object(panel.socket,'socket',side_effect=[first,second]),self.assertRaises(PermissionError):
            panel.additional_listeners(groups,(str(A.ip),13443))
        first.close.assert_called_once()
        second.close.assert_called_once()

    def test_prestart_handoff_and_missing_supervisor(self):
        policy=panel.encode(self.f,A,'local')
        with patch.object(panel,'read_config',return_value=(A,policy,'digest')), \
             patch.object(panel,'validate_live',return_value='br0'), \
             patch.object(panel,'additional_listeners') as acquire, \
             patch.dict(panel.os.environ,{'NOTIFY_SOCKET':''}):
            listener=Mock()
            listener.fileno.return_value=17
            acquire.return_value=[listener]
            with self.assertRaisesRegex(ValueError,'notification'):
                panel.prepare('br0',13443)
            listener.close.assert_called_once()
            panel.os.environ['NOTIFY_SOCKET']='@supervisor'
            with patch.object(panel.socket,'socket') as client:
                panel.prepare('br0',13443)
                notify=client.return_value.__enter__.return_value
                notify.connect.assert_called_once_with('\0supervisor')
                self.assertEqual([x.args[0] for x in notify.sendmsg.call_args_list],
                                 [[b'FDSTORE=1'],[b'BARRIER=1']])
            self.assertEqual(listener.close.call_count,2)
            with self.assertRaises(ValueError):panel.prepare('wan0',13443)
            with self.assertRaises(ValueError):panel.prepare('br0',53)
            self.assertEqual(acquire.call_count,2)

    def test_bindings_follow_interfaces_and_never_accept_a_wildcard(self):
        addr=(str(A.ip),13443)
        policy=panel.encode(self.f,A,'local')
        def received(dev,address=addr):
            sock=Mock()
            sock.getsockname.return_value=address
            sock.getsockopt.side_effect=[dev.encode(),1]
            return sock
        with patch.object(panel.socket,'SO_BINDTODEVICE',25,create=True), \
             patch.dict(panel.os.environ,{'LISTEN_FDS':'3'}),patch.object(panel.socket,'socket') as get:
            get.side_effect=[received(dev) for dev in ['br0','br20','br10']]
            sockets,access=panel.listeners(A,policy,'br0',addr)
            self.assertEqual(access,'10.73.0.0/24;10.73.20.0/24;10.73.10.0/24')
            self.assertEqual(len(sockets),3)
            for bad in [received('wan0'),received('br0'),received('br10',('0.0.0.0',13443))]:
                get.side_effect=[received('br0'),bad]
                with self.assertRaises(ValueError):panel.listeners(A,policy,'br0',addr)
            panel.os.environ['LISTEN_FDS']='1'
            with self.assertRaisesRegex(ValueError,'listeners'):panel.listeners(A,policy,'br0',addr)
