"""Offline tests for DNS on the userspace router."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, call, patch

import wizard
from gateway import tsdns as m
from gateway import updates as up
from test_options import current, facts

BASE = '10.24.0.1/23'
NAT = '-P OUTPUT ACCEPT\n-A OUTPUT -j UBIOS_OUTPUT_JUMP\n'


class RemoteDNS(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.d = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.object(m, 'D', self.d))
        stack.enter_context(patch.object(m.lan, 'D', self.d))
        stack.enter_context(patch.object(m.lan, 'FILE', self.d/'lan.json'))
        self.lans=stack.enter_context(patch.object(m.lan,'available',return_value=[['br5',BASE]]))
        self.zone=stack.enter_context(patch.object(m.lan,'zone',return_value='UBIOS_LAN_LOCAL_USER'))
        stack.enter_context(patch.object(m, 'FILE', self.d/'tsdns.json'))
        self.out = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.obj = m.config(BASE, 11053)
        self.row = dict(dev='br5',addr=BASE,src='10.24.0.0/23',zone='UBIOS_LAN_LOCAL_USER')
        (self.d/'address').write_text(BASE+'\n')
        (self.d/'ports.conf').write_text('11053 13000 13443')
        (self.d/'enabled').touch()
        (self.d/'lan.json').write_text(json.dumps([self.row]))

    def test_select_whole_management_only(self):
        self.assertEqual(m.settings(), (self.obj,self.row))
        allow=self.d/'allowed-dns'
        for src in ('10.24.0.2/32','10.24.0.0/24','10.24.2.0/23','0.0.0.0/0',''):
            allow.write_text(src)
            with self.assertRaises(ValueError):m.settings()
        allow.write_text(self.row['src'])
        self.zone.return_value='UBIOS_GUEST_LOCAL_USER'
        with self.assertRaises(ValueError):m.settings()
        self.zone.return_value=self.row['zone']
        for lans in ([],[['br5','10.24.0.2/23']],[['br0',BASE],['br5',BASE]]):
            self.lans.return_value=lans
            with self.assertRaises(ValueError):m.settings()

    def test_remote_filter_survives_local_change_pause_and_resume(self):
        extra=dict(dev='br9',addr='10.24.2.1/24',src='10.24.2.0/24',zone='UBIOS_LAN_LOCAL_USER')
        (self.d/'extra-lans').write_text(extra['addr'])
        (self.d/'allowed-dns').write_text(self.row['src']+'\n'+extra['src'])
        self.lans.return_value.append(['br9',extra['addr']])
        m.FILE.write_text(json.dumps(self.obj))
        with patch.object(m,'daemon_pid',return_value=42),patch.object(m,'identity') as identity, \
                patch.object(m.ts_options,'info',return_value=current(incoming=True,subnets=[self.row['src']])), \
                patch.object(m.lan,'command') as cmd,patch.object(m.lan,'privilege') as policy, \
                patch.object(m.lan,'probe') as probe,patch.object(m,'ensure') as ensure:
            for rows in ([self.row,extra],[self.row],[extra],[],[self.row,extra]):
                with self.subTest(rows=rows):
                    if rows:m.lan.FILE.write_text(json.dumps(rows))
                    else:m.lan.FILE.unlink()
                    m.reconcile(m.read(),True,False)
                    identity.assert_called_with(42)
                    cmd.assert_called_with('systemctl','is-active','--quiet','ucgf-adguard.service')
                    self.assertNotIn('ucgf-dns.service',str(cmd.call_args_list))
                    self.assertEqual(policy.call_args_list[-2:],[call(self.row['zone'],p) for p in m.PROTOS])
                    self.assertEqual(probe.call_args_list[-2:],[call('10.24.0.1',11053,tcp) for tcp in (False,True)])
                    ensure.assert_called_with(self.obj,True)
            self.assertEqual(ensure.call_count,5)

    def test_remote_filter_still_checks_unifi_and_adguard(self):
        with patch.object(m.lan,'command'),patch.object(m.lan,'privilege',side_effect=ValueError('denied')), \
                patch.object(m.lan,'probe') as probe:
            with self.assertRaisesRegex(ValueError,'denied'):m.healthy(self.obj,self.row)
            probe.assert_not_called()
        with patch.object(m.lan,'command'),patch.object(m.lan,'privilege'), \
                patch.object(m.lan,'probe',side_effect=OSError('unreachable')):
            with self.assertRaisesRegex(OSError,'unreachable'):m.healthy(self.obj,self.row)

    def test_remote_service_does_not_follow_local_dns_service(self):
        unit=Path(m.__file__).with_name('tsdns.service').read_text()
        self.assertNotIn('ucgf-dns.service',unit)
        for setting in ('After','PartOf','WantedBy'):
            self.assertIn(setting+'=ucgf-tailscale.service ucgf-adguard.service',unit)

    def test_validate_incomplete_config_and_modes(self):
        for f in ('site-dns','scope'):
            (self.d/f).touch()
            with self.assertRaises(ValueError):
                m.settings()
            (self.d/f).unlink()
        f=self.d/'ports.conf'
        f.write_text('1053')
        with self.assertRaises(ValueError):
            m.settings()
        f.unlink()
        f.symlink_to(self.d/'enabled')
        with self.assertRaises(ValueError):
            m.settings()

    def test_bad_ip_and_port(self):
        for addr in ('224.0.0.1/24','100.88.1.1/24','10.200.2.0/24','10.200.2.31/27',
                     '10.34.0.1/15','192.168.37.15/31','10.37.5.2/32','fd00::2/64'):
            with self.assertRaises(ValueError):
                m.config(addr,1053)
        for port in (53,1,True,'1053',65536):
            with self.assertRaises(ValueError):
                m.config(BASE,port)

    def test_owner_only_on_local_flow(self):
        for proto in m.PROTOS:
            table,chain,rule=m.action(self.obj,proto)
            self.assertEqual((table,chain), ('nat','OUTPUT'))
            for field,value in {'-o':'lo','-s':'10.24.0.1/32','-d':'10.24.0.1/32','-p':proto,
                                '--dport':'53','--uid-owner':'0','--gid-owner':str(m.GID),
                                '-j':'DNAT','--to-destination':'10.24.0.1:11053'}.items():
                self.assertEqual(rule[rule.index(field)+1],value)
            self.assertNotIn('--comment',rule)
            self.assertRegex(m.lan.chain_id((table,chain,rule)),r'^UCGF_TS_[0-9a-f]{16}$')
        with self.assertRaises(ValueError):
            m.action(self.obj,'icmp')

    def test_nat_order_and_conflicts(self):
        self.assertEqual(m.validate_output(NAT),0)
        self.assertEqual(m.validate_output(NAT.replace('-j', '-m comment --comment "UniFi default" -j')),0)
        own='-A OUTPUT -j '+m.lan.chain_id(m.action(self.obj,'udp'))+'\n'
        self.assertEqual(m.validate_output(NAT+own),1)
        for lines in ('',NAT+NAT,own+NAT,NAT+'-A OUTPUT -j REDIRECT\n',NAT+own*3,
                      NAT+'-A OUTPUT -m comment --comment '+m.TAG+' -j DNAT\n',
                      NAT+'-A OUTPUT -j UCGF_TS_ab12\n',NAT+'-A OUTPUT -j UCGF_LAN_0022334455667788\n',
                      NAT.replace('-j', '-p tcp -j'), NAT.replace('-j','-m comment --comment '+m.TAG+' -j')):
            with self.assertRaises(ValueError):
                m.validate_output(lines)
        with patch.object(m.lan,'ipt',return_value=NAT+own),patch.object(m.lan,'exists',return_value=False), \
             patch.object(m.lan,'ensure') as ensure:
            with self.assertRaises(ValueError):
                m.ensure(self.obj,True)
            ensure.assert_not_called()

    def test_no_extra_rule_when_repeated(self):
        own='-A OUTPUT -j '+m.lan.chain_id(m.action(self.obj,'udp'))+'\n'
        with patch.object(m.lan,'ipt',return_value=NAT+own*2),patch.object(m.lan,'exists',return_value=True), \
             patch.object(m.lan,'ensure') as ensure:
            m.ensure(self.obj,True)
            ensure.assert_not_called()
        with patch.object(m.lan,'ipt',side_effect=[NAT+own,NAT+own*2]), \
             patch.object(m.lan,'exists',side_effect=[True,False,True,True]),patch.object(m.lan,'ensure') as ensure:
            m.ensure(self.obj,True)
            ensure.assert_called_once_with(m.action(self.obj,'tcp'))

    def test_preferences_or_route_missing(self):
        prefs=current(incoming=True,subnets=['10.24.0.0/23'])
        with patch.object(m.ts_options,'info',return_value=prefs):
            m.check_route(self.obj)
        for delta in [dict(state='Stopped'),dict(protected=False),dict(incoming=False),
                      dict(subnets=[]),dict(subnets=['10.24.0.0/24'])]:
            with patch.object(m.ts_options,'info',return_value=dict(prefs,**delta)),self.assertRaises(ValueError):
                m.check_route(self.obj)

    def test_service_identity_and_conflict(self):
        with patch.object(m.grp,'getgrgid',return_value=object()),self.assertRaises(ValueError):
            m.group_free()
        text='Name:\ttailscaled\nUid: 0 0 0 0\nGid: 60441 60441 60441 60441\nCapPrm: 0\nCapEff: 0\nCapBnd: 0\nNoNewPrivs: 1\n'
        with patch.object(Path,'read_text',return_value=text):
            m.identity(102)
        for bad in (text.replace('60441','0'),text.replace('tailscaled','other'),text.replace('Uid: 0','Uid: 1'),
                    text.replace('CapBnd: 0','CapBnd: 40'),text.replace('NoNewPrivs: 1','NoNewPrivs: 0')):
            with patch.object(Path,'read_text',return_value=bad),self.assertRaises(ValueError):
                m.identity(102)

    def test_only_owned_settings(self):
        m.FILE.write_text(json.dumps(self.obj))
        self.assertEqual(m.read(),self.obj)
        for bad in [dict(self.obj,gid=0),dict(self.obj,tag='unrelated'),dict(self.obj,port=53),dict(self.obj,extra='x'),
                    [],{},dict(gid=m.GID),dict(self.obj,address=None),dict(self.obj,gid=float(m.GID))]:
            m.FILE.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                m.read()
        m.FILE.unlink()
        m.FILE.symlink_to(self.d/'lan.json')
        with self.assertRaises(ValueError):
            m.read()

    def test_service_is_opt_in_and_drops_capabilities(self):
        service=Path(m.__file__).with_name('tailscale.service').read_text()
        target=self.d/'current'/'tailscale.service'
        target.parent.mkdir()
        target.write_text(service)
        with self.assertRaises(ValueError):m.main('unit')
        m.FILE.write_text(json.dumps(self.obj))
        m.main('unit')
        unit=self.out.getvalue()
        self.assertEqual(target.read_text(),service)
        self.assertEqual(unit.count('--bounding-set=-all '),2)
        self.assertIn('ExecStart=/usr/bin/setpriv --regid 60441 --clear-groups --bounding-set=-all /data/ucg-fiber/current/tailscaled ',unit)
        self.assertIn('ExecStartPost=/usr/bin/setpriv --bounding-set=-all /data/ucg-fiber/current/manage ts-policy',unit)
        self.assertIn('NoNewPrivileges=yes\n',unit)
        self.assertIn('CapabilityBoundingSet=CAP_SETGID CAP_SETPCAP\n',unit)
        self.assertNotIn('CAP_NET_ADMIN',unit)
        self.assertNotIn('CAP_NET_RAW',unit)
        self.assertIn('--tun=userspace-networking',unit)
        for bad in (service.replace('[Service]','[Service]\nGroup=other'),
                    service.replace('NoNewPrivileges=yes','NoNewPrivileges=no'),
                    service.replace('CapabilityBoundingSet=','CapabilityBoundingSet=CAP_NET_ADMIN'),
                    service.replace('ts-policy','other'),service+service):
            target.write_text(bad)
            with self.assertRaises(ValueError):m.main('unit')

    def test_no_state_when_owner_match_not_supported(self):
        with patch.object(m,'check_route'),patch.object(m,'group_free'),patch.object(m.os,'access',return_value=True), \
                patch.object(m.lan,'command'),patch.object(m.lan,'ipt',return_value=NAT), \
                patch.object(m.lan,'exact',side_effect=[False,RuntimeError('unsupported')]), \
                patch.object(m,'healthy') as healthy:
            with self.assertRaises(RuntimeError):m.main('prepare')
            self.assertFalse(m.FILE.exists())
            healthy.assert_not_called()

    def test_no_state_when_group_launcher_missing(self):
        with patch.object(m,'check_route'),patch.object(m,'group_free'),patch.object(m.os,'access',return_value=False), \
                patch.object(m.lan,'command') as cmd:
            with self.assertRaisesRegex(ValueError,'setpriv'):m.main('prepare')
            self.assertFalse(m.FILE.exists())
            cmd.assert_not_called()

    def test_resume_verification_depends_on_route(self):
        m.FILE.write_text(json.dumps(self.obj))
        with patch.object(m.ts_options,'info',side_effect=[current(incoming=True,subnets=['10.24.0.0/23']),
                        current(state='Stopped'),current(incoming=True,subnets=['10.24.2.0/23'])]):
            for _ in range(3):m.main('routed')
        self.assertEqual(self.out.getvalue().split(),['yes','no','no'])

    def run_after_change(self, action, route='yes', ready=3, configured=True):
        if configured:
            m.FILE.write_text(json.dumps(self.obj))
        manage=Path(m.__file__).with_name('manage').read_text()
        script=manage.split('\ncase "${1:-}" in\n    trial|exercise|',1)[0]+r"""
D=$1
ROUTED=$3
READY=$4
ATTEMPTS=0
sleep(){ :; }
systemctl(){ [[ $1 == is-active ]]; }
ts_dns(){
    case $1 in
        routed) echo "$ROUTED" ;;
        verify)
            ATTEMPTS=$((ATTEMPTS+1))
            echo "$ATTEMPTS" >> "$D/checks"
            [[ $ATTEMPTS -ge $READY ]] ;;
        *) return 1 ;;
    esac
}
tsdns_after_change "$2"
"""
        return subprocess.run(['bash','-c',script,'test',str(self.d),action,route,str(ready)],
                              capture_output=True,text=True,timeout=5)

    def test_resume_waits_for_dns_rules(self):
        for action in ('ts-resume','ts-options','routes'):
            with self.subTest(action=action):
                result=self.run_after_change(action)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual((self.d/'checks').read_text().split(),['1','2','3'])
                (self.d/'checks').unlink()

    def test_pause_no_opt_in_or_withdrawal_skip_dns_wait(self):
        for action,route,configured in [('ts-resume','yes',False),('ts-pause','yes',True),
                                       ('routes','no',True),('ts-options','no',True)]:
            result=self.run_after_change(action,route,configured=configured)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertFalse((self.d/'checks').exists())

    def test_resume_does_not_report_success_when_dns_is_missing(self):
        result=self.run_after_change('ts-resume',ready=100)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('filtering is unconfirmed',result.stdout)
        self.assertTrue(m.FILE.exists())

    def test_unknown_route_state_fails_closed(self):
        result=self.run_after_change('ts-options','unknown')
        self.assertNotEqual(result.returncode,0)
        self.assertFalse((self.d/'checks').exists())

    def test_unchanged_on_partial_failure_and_recovery(self):
        m.FILE.write_text(json.dumps(self.obj))
        with patch.object(m,'reconcile',side_effect=[ValueError('failed'),None]) as reconcile, \
                patch.object(m,'clear') as clear,patch.object(m.time,'sleep',side_effect=[None,KeyboardInterrupt]):
            with self.assertRaises(KeyboardInterrupt):m.watch()
            clear.assert_called_once_with(self.obj)
            self.assertEqual(reconcile.call_count,2)
            self.assertEqual(m.read(),self.obj)

    def test_permission_to_enable_is_explicit(self):
        for inputs,method in [(['1'],'tsdns-status'),(['2','1'],'tsdns-on'),(['3','1'],'tsdns-off'),
                              (['2','yes'],None),(['4'],None),(['3','n'],None)]:
            run=Mock()
            with patch('builtins.input',side_effect=inputs):
                wizard.remote_dns(run)
            if method:run.assert_called_once_with(method)
            else:run.assert_not_called()

    def test_only_on_installed_pair(self):
        for profile in ('both','adguard','tailscale'):
            for available in (False,True):
                f=facts()
                f.tsdns=available
                f.apps=profile
                key='adguard' if profile=='adguard' else 'tailscale'
                with patch.object(wizard.selector,'catalog',return_value=key), patch.object(wizard,'choice',return_value=1) as choose:
                    wizard.maintenance_choice(f,False,False)
                    self.assertEqual('Tailscale DNS with AdGuard' in choose.call_args.args[1],available and profile=='both')

    def test_remove_even_if_one_rule_failed(self):
        with patch.object(m.lan,'remove',side_effect=[RuntimeError(),None]) as remove:
            with self.assertRaises(ValueError):m.clear(self.obj)
            self.assertEqual(remove.call_count,2)

    def test_withdraw_instead_of_capturing_after_failure(self):
        m.FILE.write_text(json.dumps(self.obj))
        with patch.object(m,'reconcile',side_effect=ValueError('failed')), \
             patch.object(m,'clear') as clear,patch.object(m.time,'sleep',side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):m.watch()
            clear.assert_called_once_with(self.obj)

    def test_142_optional_pair_only(self):
        from test_continuity import SafeRelease
        test=SafeRelease()
        test.setUp()
        self.addCleanup(test.doCleanups)
        for obj,ver in [(test.old,'1.4.1'),(test.new,'1.4.2')]:
            (obj/'versions').write_text('UniFi Gateway '+ver+' · arm64 · AdGuard Home v1.0.3 · Tailscale 1.106.6')
            up.refresh_manifest(obj,test.names)
        with patch.object(up,'D',self.d):
            self.assertFalse(up.menu_only(test.old,test.new))
            for n in ('tsdns.service','tsdns.py','unexpected'):
                (test.new/n).write_text(n)
                test.names.append(n)
                up.refresh_manifest(test.new,test.names)
                self.assertEqual(up.menu_only(test.old,test.new),n=='tsdns.py')
                if n=='tsdns.py':
                    m.FILE.touch()
                    self.assertFalse(up.menu_only(test.old,test.new))
                    m.FILE.unlink()
