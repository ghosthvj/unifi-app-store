"""Read-only AdGuard DHCP checks. No live gateway, DHCP packets or client data."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch

from gateway import lan
import ucg
import wizard as w
import router
from test_wizard import facts,HOST


MAIN='10.30.0.1/23=10.30.0.0/23'
GUEST='172.21.9.33/27=172.21.9.32/27'
DEVICE='10.30.0.1/23=10.30.1.34/32'
MAIN_TAG='net_Office_br0_10-30-0-0-23'
GUEST_TAG='net_Guest_WiFi_br22_172-21-9-32-27'


def pool(tag=MAIN_TAG,servers='10.30.0.1',opt='option:dns-server'):
    scope=('10.30.0.44,10.30.1.202,255.255.254.0' if tag==MAIN_TAG else
           '172.21.9.35,172.21.9.61,255.255.255.224')
    return (f'dhcp-range=set:{tag},{scope},86400\n'
            f'dhcp-host=set:{tag},client-data-never-shown\n'
            f'dhcp-option=tag:{tag},option:router,10.30.0.1\n'
            f'dhcp-option=tag:{tag},{opt},{servers}\n')


class DHCP(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.current=self.root/'dnsmasq.dhcp.conf.d'
        self.older=self.root/'dnsmasq.conf.d'
        self.current.mkdir()
        self.older.mkdir()
        self.main=self.current/'dhcp.dhcpServers-net_one.conf'
        self.guest=self.current/'dhcp.dhcpServers-net_two.conf'
        p=patch.object(lan,'DHCP_DIRS',(self.current,self.older))
        p.start()
        self.addCleanup(p.stop)

    def render(self,scopes,**kwargs):
        with redirect_stdout(io.StringIO()) as out,patch.object(w,'width',return_value=84):
            w.show_dhcp([],scopes,**kwargs)
        return ' '.join(out.getvalue().split())

    def test_exact_address_and_multiple_networks_without_writes(self):
        self.main.write_text(pool())
        self.guest.write_text(pool(GUEST_TAG,'172.21.9.33,1.1.1.1'))
        snapshot={p:p.read_bytes() for p in self.current.iterdir()}
        with patch.object(lan.os,'open',wraps=os.open) as opened,patch.object(sp,'run') as command:
            with patch.object(lan,'command',side_effect=AssertionError('unexpected command')):
                view=self.render([MAIN,GUEST])
            command.assert_not_called()
            self.assertTrue(opened.call_count)
            for args,_ in opened.call_args_list:
                self.assertEqual(args[1]&os.O_ACCMODE,os.O_RDONLY)
                self.assertFalse(args[1]&(os.O_CREAT|os.O_TRUNC))
                self.assertTrue(args[1]&os.O_NOFOLLOW)
        self.assertIn('Change · Guest_WiFi (172.21.9.32/27)',view)
        self.assertIn('172.21.9.33, 1.1.1.1 → 172.21.9.33 only',view)
        self.assertIn('Settings → Networks',view)
        self.assertNotIn('Office',view)
        self.assertNotIn('client-data',view)
        self.assertEqual(snapshot,{p:p.read_bytes() for p in self.current.iterdir()})

    def test_only_selected_networks_and_no_secondary_bypass(self):
        self.main.write_text(pool(servers='10.30.0.1,10.30.0.1'))
        self.guest.write_text(pool(GUEST_TAG,'8.8.8.8,172.21.9.33'))
        self.assertIn('already use their gateway',self.render([MAIN]))
        self.assertNotIn('8.8.8.8',self.render([MAIN]))
        self.assertNotIn('10.30.0.1',self.render([GUEST]))
        self.assertIn('→ 172.21.9.33 only',self.render(['--shared-listener',MAIN,GUEST]))
        self.assertEqual(set(lan.dhcp_records(['10.30.0.0/23'])),{'10.30.0.0/23'})

    def test_numeric_option_force_and_private_resolver(self):
        for opt in ('6','option:6','option:dns-server'):
            self.main.write_text(pool(servers='10.30.0.90',opt=opt).replace('dhcp-option=','dhcp-option-force = '))
            self.assertIn('10.30.0.90 → 10.30.0.1 only',self.render([MAIN],review=True))

    def test_legacy_directory_only_when_current_is_absent(self):
        (self.older/self.main.name).write_text(pool())
        self.assertIn('Verify',self.render([MAIN]))
        self.current.rmdir()
        self.assertIn('already use their gateway',self.render([MAIN]))

    def test_static_only_and_implicit_mask_require_matching_network(self):
        for value in (pool().replace('10.30.1.202','static'),
                      pool().replace('255.255.254.0,86400','12h')):
            self.main.write_text(value)
            self.assertIn('already use their gateway',self.render([MAIN]))
        self.main.write_text(pool().replace('255.255.254.0,86400','12h').replace('10-30-0-0-23','10-32-0-0-23'))
        self.assertIn('Verify',self.render([MAIN]))

    def test_unavailable_or_ambiguous_never_claims_a_match(self):
        for bad in (None,'',pool().split('option:dns-server')[0],pool(servers='0.0.0.0'),
                    pool(servers='10.30.0.1,bad'),pool().replace('tag:net_', 'tag:other_'),
                    pool().replace('10-30-0-0-23','10-30-2-0-23'),pool().replace('10.30.1.202','10.31.0.1'),
                    pool()+'dhcp-option=tag:device,6,9.9.9.9\n',pool()*2):
            with self.subTest(bad=bad):
                if bad is not None:self.main.write_text(bad)
                result=self.render([MAIN])
                self.assertIn('Verify',result)
                self.assertIn('10.30.0.1 only',result)
                self.assertNotIn('Change ·',result)
                self.assertNotIn('already use',result)
        self.main.write_text(pool())
        self.guest.write_text(pool(servers='8.8.4.4'))
        self.assertIn('Verify',self.render([MAIN]))

    def test_skip_special_and_unrelated_files(self):
        other=self.root/'other'
        other.write_text(pool())
        self.main.symlink_to(other)
        self.assertIn('Verify',self.render([MAIN]))
        self.main.unlink()
        (self.current/'unrelated.conf').write_text(pool())
        self.assertIn('Verify',self.render([MAIN]))
        self.main.write_bytes(b'X'*(lan.DHCP_LIMIT+1))
        self.assertIn('Verify',self.render([MAIN]))
        self.main.write_bytes(b'\xffinvalid')
        self.assertIn('Verify',self.render([MAIN]))

    def test_no_dhcp_change_advice_for_one_device_or_dashboard_only(self):
        with patch.object(w,'dhcp_records') as reader:
            self.assertEqual(self.render([]),'')
            test=self.render([DEVICE])
            self.assertIn('10.30.1.34',test)
            self.assertIn('10.30.0.1',test)
            self.assertIn('Leave DHCP unchanged',test)
            self.assertNotIn('Settings → Networks',test)
            reader.assert_not_called()

    def test_ssh_reads_only_on_the_gateway_and_limits_output(self):
        self.main.write_text(pool(servers='10.30.0.80'))
        with patch.object(w,'dhcp_records') as local,patch.object(sp,'check_output') as remote:
            remote.return_value=json.dumps({'10.30.0.0/23':['Office',['8.8.8.8']]}).encode()
            rows=w.dhcp_advice(['ssh','example'],[MAIN])
            local.assert_not_called()
            self.assertEqual(rows,[('change','Office (10.30.0.0/23)','10.30.0.1',['8.8.8.8'])])
            self.assertEqual(remote.call_args.args[0],['ssh','example','python3 -IB - dhcp-dns 10.30.0.0/23'])
            self.assertEqual(remote.call_args.kwargs['input'],(ucg.GATEWAY/'lan.py').read_bytes())
            remote.return_value=b'{"10.30.0.0/23":["unsafe\\u001b[0m",["invalid"]]}'
            self.assertEqual(w.dhcp_advice(['ssh','example'],[MAIN]),[('verify','10.30.0.0/23','10.30.0.1',None)])
            remote.side_effect=sp.TimeoutExpired('example',8)
            self.assertEqual(w.dhcp_advice(['ssh','example'],[MAIN])[0][0],'verify')

    def test_read_only_probe_works_before_install(self):
        with patch.object(lan,'D',self.root/'missing'),redirect_stdout(io.StringIO()) as out:
            self.guest.write_text(pool(GUEST_TAG,'1.1.1.1'))
            lan.main('dhcp-dns','172.21.9.32/27')
        self.assertEqual(json.loads(out.getvalue()),{'172.21.9.32/27':['Guest_WiFi',['1.1.1.1']]})

    def test_review_and_recheck_without_changing_selection(self):
        self.main.write_text(pool(servers='9.9.9.9'))
        with redirect_stdout(io.StringIO()) as out,patch('builtins.input',side_effect=['1','2']):
            plan=w.configure('adguard',facts(),HOST)
            self.assertFalse(plan.summary(ssh=[]))
        self.assertIn('9.9.9.9 → 10.30.0.1 only',out.getvalue())
        (self.root/'address').write_text('10.30.0.1/23')
        (self.root/'lan.json').write_text(json.dumps([dict(addr='10.30.0.1/23',src='10.30.0.0/23',
                                                           dev='br0',zone='UBIOS_LAN_LOCAL_USER')]))
        with patch.object(router,'D',self.root),patch.object(ucg,'execute') as write:
            for dns,expected in [('9.9.9.9','Change ·'),('10.30.0.1','already use their gateway')]:
                self.main.write_text(pool(servers=dns))
                with redirect_stdout(io.StringIO()) as view,patch('builtins.input',return_value=''):
                    router.edit_dns()
                    self.assertIn(expected,view.getvalue())
            write.assert_not_called()

    def test_long_report_lists_every_lan(self):
        scopes=[f'10.30.{i}.254/24=10.30.{i}.0/24' for i in range(16)]
        with patch.object(w.selector,'reserved_rows',4),patch.object(w.selector,'menu_picker',return_value=1) as pager, \
                patch.object(w.selector,'viewport',return_value=os.terminal_size((80,18))):
            result=self.render(scopes)
        for i in range(16):self.assertIn(f'10.30.{i}.254 only',result)
        self.assertGreater(pager.call_count,1)
