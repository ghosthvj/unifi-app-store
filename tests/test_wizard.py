"""Pruebas del asistente y de la selección de reglas. Sin red ni privilegios."""
import contextlib
import io
import unittest
from pathlib import Path
from unittest.mock import patch, call, Mock
import tempfile

import instalar as w
import ucg
from gateway import lan as dns

HOST="10.30.0.1"
BASE="""UCG_ARCH=arm64
UCG_OS=6.0.19
UCG_NETWORK=11.1.61
UCG_EXISTS=0
UCG_BUSY=53 1053 13443
UCG_APPS=both
UCG_LAN=br0 10.30.0.1/23
UCG_LAN=br22 172.21.9.33/27
UCG_ZONE=br0 UBIOS_LAN_LOCAL_USER
UCG_ZONE=br22 UBIOS_GUEST_LOCAL_USER
UCG_LINK=yes yes route dns
UCG_PEER=10.30.1.34
"""

def facts(text=BASE):
    return ucg.Facts.parse(text)

class Wizard(unittest.TestCase):
    def setUp(self):
        self.out=contextlib.redirect_stdout(io.StringIO())
        self.out.__enter__()
        self.addCleanup(self.out.__exit__,None,None,None)

    def test_gateway_input(self):
        self.assertEqual(w.endpoint('10.100.0.1:2222'),('10.100.0.1','2222'))
        self.assertEqual(w.endpoint('172.21.9.33')[1],'22')
        for v in ['1.1.1.1','::1','10.0.0.1:0','bad','10.0.0.1:65536','10.0.0.1:22;env','127.0.0.1']:
            with self.assertRaises(ValueError):w.endpoint(v)

    def test_only_one_device(self):
        with patch('builtins.input',return_value=''):
            opts,scopes=w.adguard_settings(facts(),HOST)
        self.assertEqual(opts,['--lan','10.30.0.1/23','--panel-from','10.30.1.34','--dns-from','10.30.1.34'])
        self.assertEqual(scopes,['10.30.0.1/23=10.30.1.34/32'])

    def test_multiple_networks(self):
        with patch('builtins.input',side_effect=['3','2,1','']):
            opts,scopes=w.adguard_settings(facts(),HOST)
        self.assertIn('--extra-lan',opts)
        self.assertEqual(scopes,['10.30.0.1/23=10.30.0.0/23','172.21.9.33/27=172.21.9.32/27'])

    def test_nothing_opened_for_local_mode(self):
        with patch('builtins.input',side_effect=['4','']):
            opts,scopes=w.adguard_settings(facts(),HOST)
        self.assertIn('--local-dns',opts)
        self.assertEqual(scopes,[])

    def test_duplicate_and_remote_operators(self):
        for text in [BASE.replace('10.30.1.34','10.95.0.3'),BASE+'UCG_ZONE=br0 UBIOS_LAN_LOCAL_USER\n',
                     BASE+'UCG_LAN=br0 10.70.0.1/23\n',BASE.replace('UBIOS_LAN','UBIOS_WAN')]:
            with self.assertRaises(ValueError):w.adguard_settings(facts(text),HOST)

    def test_reject_selection(self):
        nets=w.networks(facts(),HOST)
        for t in ['1,1','2','1,0','1,n','1,2,','']:
            with self.assertRaises(ValueError):w.selection(t,nets)

    def test_cancel_before_trial(self):
        with patch.object(ucg,'main',return_value=facts()) as cli,patch('builtins.input',side_effect=['1','','cancelar']):
            w.wizard(HOST,'22','adguard',['ssh'])
        self.assertEqual([x.args[0][6] for x in cli.call_args_list],['doctor','plan'])

    def test_no_adguard_credentials_for_tailscale(self):
        with patch.object(ucg,'execute',return_value=facts()),patch.object(ucg,'package') as pack, \
             patch.object(ucg,'upload'),patch.object(ucg,'credentials') as password:
            ucg.main(['--host',HOST,'--apps','tailscale','install'])
            password.assert_not_called()
            self.assertIsNone(pack.call_args.args[1])
            self.assertEqual(pack.call_args.kwargs['apps'],'tailscale')
            self.assertFalse(pack.call_args.kwargs['seed'])

    def test_tailscale_flow_no_panel_or_dns(self):
        with patch.object(ucg,'main',return_value=facts()) as cli,patch('builtins.input',side_effect=['INSTALAR','2','gateway-lab']), \
            patch.object(w,'wizard_status') as status, \
            patch.object(w,'verify_https') as panel,patch.object(w,'enable_dns') as dns_on:
            w.wizard(HOST,'2222','tailscale',['ssh'])
        status.assert_called_once_with(['ssh'],preparing=True)
        panel.assert_not_called()
        dns_on.assert_not_called()
        acts=[x.args[0][6:] for x in cli.call_args_list]
        self.assertIn(['login','--hostname','gateway-lab'],acts)
        self.assertIn(['trial'],acts)
        self.assertIn(['install'],acts)
        self.assertNotIn(['routes'],acts)

    def test_update_preserves_installed_selection(self):
        before=facts(BASE.replace('EXISTS=0','EXISTS=1').replace('APPS=both','APPS=adguard'))
        with patch.object(ucg,'execute',return_value=before),patch.object(ucg,'package') as pack,patch.object(ucg,'upload'):
            ucg.main(['--host',HOST,'update'])
        self.assertEqual(pack.call_args.kwargs['apps'],'adguard')

    def test_existing_site_protected(self):
        prev=facts(BASE.replace('EXISTS=0','EXISTS=1')+'UCG_CUSTOM=1\n')
        with patch.object(ucg,'execute',return_value=prev),patch.object(ucg,'upload') as send:
            with self.assertRaises(ValueError):ucg.main(['--host',HOST,'update'])
            send.assert_not_called()

    def test_only_requested_binaries(self):
        for arch in ucg.PLATFORMS:
            for apps,names in [('tailscale',{'tailscale','tailscaled'}),('adguard',{'AdGuardHome'}),
                               ('both',{'tailscale','tailscaled','AdGuardHome'})]:
                got={x for _,_,m in ucg.selected_sources(arch,apps).values() for x in m}
                self.assertEqual(got,names)

    def test_invalid_args_before_ssh(self):
        with patch.object(ucg,'execute') as ssh:
            for args in [['--apps','tailscale','install','--four-lists'],
                         ['lan-on','--scope','10.7.0.1/24=10.7.2.33'],
                         ['lan-on','--scope','10.7.0.1/24=10.7.0.1'],
                         ['lan-on','--scope','10.7.0.1/24=10.7.0.8','--scope','10.7.0.1/25=10.7.0.7']]:
                with self.assertRaises(ValueError):ucg.main(args)
            ssh.assert_not_called()

    def test_site_manager_guard(self):
        for changed in ['unknown yes route dns','yes unknown route dns','yes yes altered dns','yes yes route altered']:
            with self.assertRaises(RuntimeError):w.ensure_link(facts(),facts(BASE.replace('yes yes route dns',changed)))
        w.ensure_link(facts(),facts())

    def test_dns_rollback_if_site_manager_changes(self):
        scopes=['10.30.0.1/23=10.30.1.34/32']
        with patch.object(ucg,'execute') as ssh,patch.object(w,'probe'),patch.object(w,'check_domain'):
            with self.assertRaises(RuntimeError):
                w.enable_dns([],HOST,scopes,facts(),lambda:facts(BASE.replace('yes yes','unknown yes')))
        self.assertEqual(ssh.call_args_list,[call([],'lan-preview',scopes),call([],'lan-on',scopes),call([],'dns-off')])

    def test_dns_rollback_if_upstream_blocked(self):
        with patch.object(ucg,'execute') as ssh,patch.object(w,'probe'),patch.object(w,'check_domain',side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):w.enable_dns([],HOST,['test'],facts(),facts)
            self.assertEqual(ssh.call_args,call([],'dns-off'))

    def test_empty_or_blocked_address(self):
        with patch.object(w.socket,'socket') as sock:
            server=sock.return_value.__enter__.return_value
            def answer(addr):
                ask=server.sendall.call_args.args[0]
                return ask[:2]+b'\x81\x80\0\1\0\1\0\0\0\0'+ask[12:]+b'\xc0\x0c\0\1\0\1\0\0\0\x0a\0\4'+addr
            for addr in [b'\0\0\0\0',b'\x7f\0\0\1',b'']:
                server.recv.side_effect=lambda n:answer(addr)
                with self.assertRaises(ValueError):w.check_domain(HOST,'example.org')
            server.recv.side_effect=lambda n:answer(b'\xc0\0\2\x7b')
            w.check_domain(HOST,'example.org')

    def test_reject_bad_list_before_install(self):
        def fake_curl(argv,check):
            Path(argv[-2]).write_bytes(b'<html>'+b'X\n'*2000)
        with patch.object(ucg.sp,'run',side_effect=fake_curl) as curl:
            with self.assertRaises(ValueError):ucg.seed_list(987654321)
            curl.assert_not_called()
            with self.assertRaises(ValueError):ucg.seed_list(1)

class DNSPolicy(unittest.TestCase):
    entry={'dev':'br22','addr':'172.21.9.33/27','src':'172.21.9.32/27','zone':'UBIOS_GUEST_LOCAL_USER'}
    def test_reject_non_lan(self):
        for field,value in [('dev','br22;id'),('zone','UBIOS_WAN_LOCAL_USER'),('addr','1.1.1.1/24'),
                            ('src','0.0.0.0/0'),('src','172.21.9.33/32')]:
            with self.assertRaises(ValueError):dns.parse_row(dict(self.entry,**{field:value}))

    def test_preserve_native_dns_and_guest_fences(self):
        allow,redirect=dns.actions(self.entry,'tcp',1054)
        self.assertIn('--ctorigdstport',allow[2])
        self.assertEqual(allow[2][allow[2].index('--ctorigdstport')+1],'53')
        self.assertIn('172.21.9.33/32',allow[2])
        self.assertIn('172.21.9.33:1054',redirect[2])
        with patch.object(dns,'exists',return_value=False),patch.object(dns,'ipt') as ipt:
            dns.ensure(redirect)
            self.assertEqual(ipt.call_args.args[:3],('nat','-A','PREROUTING'))

    def test_default_block_before_dns(self):
        deny='-m set --match-set UBIOS_blocked_clients_abc src -j DROP'.split()
        permit='-p udp -m udp --dport 53 -j ACCEPT'.split()
        with patch.object(dns,'rules',return_value=[deny,permit,['-j','DROP']]):
            self.assertEqual(dns.privilege('x','udp'),3)
        for rows in [[['-j','DROP'],permit],[['-p','udp','--dport','53','-j','REJECT'],permit],[]]:
            with patch.object(dns,'rules',return_value=rows),self.assertRaises(ValueError):dns.privilege('x','udp')

    def test_ambiguous_interface(self):
        with patch.object(dns,'rules',return_value=[['-i','br22','-j',self.entry['zone']]]*2):
            with self.assertRaises(ValueError):dns.zone('br22')

    def test_only_loopback_can_health_check_private_pilot(self):
        lines='\n'.join(f'{p} x x x 172.21.9.33:1054' for p in dns.PROTOS)
        with patch.object(dns,'command',return_value=lines),patch.object(dns,'probe') as probe:
            dns.healthy([self.entry],1054)
            self.assertEqual(probe.call_args_list,[call('127.0.0.1',1054,False),call('127.0.0.1',1054,True)])

    def test_unknown_boot_version_skips_services(self):
        for name in ('adguard','tailscale','dns'):
            unit=(ucg.GATEWAY/(name+'.service')).read_text()
            prefix='+' if name in ('adguard','tailscale') else ''
            self.assertIn('ExecCondition='+prefix+'/data/ucg-fiber/current/manage startup '+name,unit)
            self.assertNotIn('ExecStart=+',unit)
            if prefix:
                self.assertIn('ProtectSystem=strict',unit)
                self.assertIn('CapabilityBoundingSet=\n',unit)
            self.assertNotIn(r'\n',unit)

if __name__=='__main__':unittest.main()
