"""Pruebas de Tailscale y de la escucha compartida sin usar ninguna cuenta."""
import contextlib
import io
import ipaddress as ip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock,call,patch
import instalar as w
import ucg
from gateway import lan,ts_options as ts

HOST='10.24.0.1'
def facts():
    return ucg.Facts.parse("""UCG_ARCH=arm64
UCG_OS=6.0.19
UCG_NETWORK=11.1.61
UCG_EXISTS=1
UCG_BUSY=53
UCG_APPS=both
UCG_TS_OPTIONS=1
UCG_LAN=br0 10.24.0.1/23
UCG_LAN=br4 172.30.0.17/28
UCG_ZONE=br0 UBIOS_LAN_LOCAL_USER
UCG_ZONE=br4 UBIOS_GUEST_LOCAL_USER
UCG_LINK=yes yes route dns
UCG_PEER=10.24.0.2
""")

def current(**kwargs):
    before=dict(state='Running',hostname='gateway',incoming=False,subnets=[],exit_node=False,protected=True)
    return dict(before,**kwargs)

def prefs(**kwargs):
    safe=dict(Hostname='gateway',ShieldsUp=True,CorpDNS=False,RouteAll=False,RunSSH=False,NetfilterMode=0,
              AdvertiseRoutes=None,Persist={'unrelated':'EXCLUDED'})
    return dict(safe,**kwargs)

class Settings(unittest.TestCase):
    def setUp(self):
        c=contextlib.redirect_stdout(io.StringIO())
        c.__enter__()
        self.addCleanup(c.__exit__,None,None,None)
    def test_only_safe_fields(self):
        data=ts.public('Running',prefs())
        self.assertEqual(data,current())
        self.assertNotIn('EXCLUDED',json.dumps(data))
        for k in ('RouteAll','RunSSH','CorpDNS','NetfilterMode','ExitNodeID','ExitNodeIP'):
            self.assertFalse(ts.public('Running',prefs(**{k:True}))['protected'])
    def test_exit_and_subnets(self):
        data=ts.public('Running',prefs(ShieldsUp=False,AdvertiseRoutes=['::/0','0.0.0.0/0','10.25.0.0/24']))
        self.assertEqual(data,current(exit_node=True,subnets=['10.25.0.0/24'],incoming=True))
        for items in [['::/0'],['0.0.0.0/0'],['10.2.0.0/15'],['1.1.1.1/32'],['10.2.0.0/16','10.2.0.0/17']]:
            with self.assertRaises(ValueError):ts.public('Running',prefs(AdvertiseRoutes=items))
    def test_malformed_prefs(self):
        for val in [prefs(ShieldsUp=1),prefs(Hostname='bad\nvalue'),prefs(AdvertiseRoutes='all'),{}]:
            with self.assertRaises(ValueError):ts.public('Running',val)
    def test_static_protections(self):
        for exit_node in (True,False):
            for routes in ([],['10.25.0.0/24']):
                items=ts.args_for('new',routes,exit_node,True)
                for flag in ts.PROTECTED:self.assertIn(flag,items)
                self.assertIn('--shields-up=false',items)
                self.assertIn('--advertise-exit-node='+str(exit_node).lower(),items)
                if exit_node or routes:
                    with self.assertRaises(ValueError):ts.args_for('new',routes,exit_node,False)
    def test_connected_only(self):
        nets=ts.checked_networks(['10.24.0.0/23'])
        record='br0 10.24.0.1/23\n'
        rule='-A UBIOS_INPUT_USER_HOOK -i br0 -m comment --comment remark -j UBIOS_LAN_LOCAL_USER\n'
        with patch.object(ts,'run',side_effect=[record,rule]):ts.connected(nets)
        for inventory,policy in [(record,rule*2),(record*2,rule),(record+'br0 10.3.0.1/24\n',rule),
                                 (record,rule.replace('_LAN','_WAN')),('',rule)]:
            with patch.object(ts,'run',side_effect=[inventory,policy]),self.assertRaises(ValueError):
                ts.connected(nets)
    def test_no_route_on_simple_choice(self):
        run=Mock()
        with patch('builtins.input',side_effect=['2','edge']):
            w.tailscale(run,facts(),HOST)
        run.assert_called_once_with('login','--hostname','edge')
    def test_multi_selection(self):
        run=Mock()
        with patch('builtins.input',side_effect=['3','edge','2','2','2,1','2','ANUNCIAR']):
            w.tailscale(run,facts(),HOST)
        self.assertEqual(run.call_args_list,[call('login','--hostname','edge'),
            call('ts-options','--hostname','edge','--allow-incoming','--exit-node','--subnet','172.30.0.16/28','--subnet','10.24.0.0/23')])
    def test_exit_only_and_no_route(self):
        for flag,confirm,extra in [('1','APLICAR',[]),('2','ANUNCIAR',['--exit-node'])]:
            run=Mock()
            with patch('builtins.input',side_effect=['3','edge','2','1',flag,confirm]):
                w.tailscale(run,facts(),HOST)
            run.assert_called_with('ts-options','--hostname','edge','--allow-incoming',*extra)
    def test_proposed_node_is_not_shown_as_connected(self):
        run=Mock()
        output=io.StringIO()
        with contextlib.redirect_stdout(output), patch('builtins.input',side_effect=['3','edge','2','2','1','2','NO']):
            w.tailscale(run,facts(),HOST)
        text=output.getvalue()
        self.assertIn('opciones por confirmar · edge',text)
        self.assertIn('apruebes el enlace',text)
        self.assertNotIn('Tailscale · conectado',text)
        run.assert_not_called()

    def test_existing_state_is_distinct_from_edited_options(self):
        run=Mock(return_value=current())
        output=io.StringIO()
        with contextlib.redirect_stdout(output), patch('builtins.input',side_effect=['2','nuevo','1','NO']):
            w.tailscale(run,facts(),HOST,True)
        text=output.getvalue()
        self.assertIn('Tailscale · conectado · gateway',text)
        self.assertIn('opciones por confirmar · nuevo',text)
        self.assertNotIn('conectado · nuevo',text)
        self.assertNotIn('apruebes el enlace',text)
        run.assert_called_once_with('ts-info')

    def test_cancel_before_login(self):
        run=Mock()
        with patch('builtins.input',side_effect=['3','edge','2','2','1','2','NO']):
            w.tailscale(run,facts(),HOST)
        run.assert_not_called()
    def test_confirm_new_name_only(self):
        run=Mock(return_value=current())
        with patch('builtins.input',side_effect=['2','edge','1','APLICAR']):
            w.tailscale(run,facts(),HOST,True)
        self.assertEqual(run.call_args_list,[call('ts-info'),call('ts-options','--hostname','edge')])
    def test_old_routes_need_confirmation(self):
        run=Mock(return_value=current(incoming=True,subnets=['10.24.0.0/23']))
        with patch('builtins.input',side_effect=['2','','1','']):
            w.tailscale(run,facts(),HOST,True)
        run.assert_called_once_with('ts-info')
    def test_select_different_lan(self):
        nets=w.networks(facts(),HOST)
        self.assertEqual(w.share_selection('2',nets),['172.30.0.16/28'])
        for text in ['-1','1,1','1,0','1;2','3','1,']:
            with self.assertRaises(ValueError):w.share_selection(text,nets)
    def test_cmd_explicit(self):
        with patch.object(ucg,'execute') as go:
            ucg.main(['ts-options','--hostname','main','--allow-incoming'])
            self.assertEqual(go.call_args.args[2],['','false','true','main'])
            go.reset_mock()
            for flags in [['--exit-node'],['--subnet','10.24.0.0/23'],['--hostname','bad;name']]:
                with self.assertRaises(ValueError):ucg.main(['ts-options',*flags])
            go.assert_not_called()
    def test_pause_resume(self):
        with patch.object(ts,'info',return_value=current()) as info,patch.object(ts,'wait') as wait,patch.object(ts,'ts') as go:
            ts.change('ts-pause')
            go.assert_called_once_with('down')
            wait.assert_called_once_with({'state':'Stopped'})
            info.return_value=current(state='Stopped')
            ts.change('ts-resume')
            up_call=go.call_args_list[-2].args
            self.assertEqual(up_call[0],'up')
            self.assertIn('--shields-up=true',up_call)
            self.assertIn('--advertise-routes=',up_call)
            go.assert_called_with('set','--auto-update=false')
            wait.assert_called_with(current())
    def test_failed_resume_undoes_partial_connection(self):
        with patch.object(ts,'info',return_value=current(state='Stopped')),patch.object(ts,'wait') as wait,\
                patch.object(ts,'ts',side_effect=['',ValueError('set'), '']) as go:
            with self.assertRaisesRegex(ValueError,'sigue en pausa'):ts.change('ts-resume')
            go.assert_called_with('down')
            wait.assert_called_once_with({'state':'Stopped'})
    def test_no_relogin_on_change(self):
        with patch.object(ts,'info',return_value=current()),patch.object(ts,'wait') as wait,patch.object(ts,'ts') as go:
            ts.change('ts-options','','false','true','')
            self.assertEqual(go.call_args.args[0],'set')
            wait.assert_called_once_with(current(incoming=True))
    def test_recover_if_not_confirmed(self):
        with patch.object(ts,'info',return_value=current()),patch.object(ts,'wait',side_effect=[ValueError(),None]),patch.object(ts,'ts') as go:
            with self.assertRaisesRegex(ValueError,'restaurado'):ts.change('ts-options','','false','true','')
            self.assertEqual(go.call_count,2)
            self.assertIn('--shields-up=true',go.call_args.args)
    def test_pause_when_restore_fails(self):
        with patch.object(ts,'info',return_value=current()),patch.object(ts,'wait',side_effect=ValueError()),patch.object(ts,'ts') as go:
            with self.assertRaisesRegex(ValueError,'pausado'):ts.change('ts-options','','false','true','')
            go.assert_called_with('down')
    def test_never_set_if_disconnected(self):
        for old in [current(protected=False),current(state='NeedsLogin'),current(state='Stopped')]:
            with patch.object(ts,'info',return_value=old),patch.object(ts,'ts') as go:
                with self.assertRaises(ValueError):ts.change('ts-options','','true','true','edge')
                go.assert_not_called()
    def test_login_sanitized(self):
        unknown=dict(current(),extra='unexpected')
        with patch.object(ucg.sp,'check_output',return_value=json.dumps(unknown)):
            with self.assertRaises(ValueError):ucg.execute(['ssh'],'ts-info')
    def test_skip_archived_adoption(self):
        before=facts()
        before.ts_options=False
        run=Mock()
        w.tailscale(run,before,HOST,True)
        run.assert_not_called()

class SharedDNS(unittest.TestCase):
    rows=[dict(dev='br0',addr='10.24.0.1/23',src='10.24.0.0/23',zone='UBIOS_LAN_LOCAL_USER',target=HOST),
          dict(dev='br4',addr='172.30.0.17/28',src='172.30.0.16/28',zone='UBIOS_GUEST_LOCAL_USER',target=HOST)]
    def test_original_dns_only(self):
        lan.validate(self.rows)
        for proto in ('tcp','udp'):
            allow,redirect=lan.actions(self.rows[1],proto,1053)
            self.assertIn('10.24.0.1/32',allow[2])
            self.assertIn('172.30.0.17',allow[2])
            self.assertIn('172.30.0.17/32',redirect[2])
            self.assertEqual(redirect[2][-1],'10.24.0.1:1053')
            self.assertIn('--ctorigdstport',allow[2])
    def test_local_only(self):
        for dest in ['8.8.8.8','10.24.0.2','127.0.0.1','172.30.0.17',None]:
            with self.assertRaises(ValueError):lan.validate([self.rows[0],dict(self.rows[1],target=dest)])
    def test_shared_plan(self):
        with TemporaryDirectory() as tmp,patch.object(lan,'D',Path(tmp)),patch.object(lan,'zone',side_effect=[r['zone'] for r in self.rows]), \
             patch.object(lan,'available',return_value=[(r['dev'],r['addr']) for r in self.rows]):
            (Path(tmp)/'address').write_text(self.rows[0]['addr'])
            (Path(tmp)/'extra-lans').write_text(self.rows[1]['addr'])
            got=lan.plan(['--shared-listener']+[r['addr']+'='+r['src'] for r in self.rows])
            self.assertEqual(got,self.rows)
    def test_shared_probe_checks_existing_socket(self):
        lines='\n'.join(f'{p} x x x {HOST}:1053' for p in lan.PROTOS)
        with patch.object(lan,'command',return_value=lines),patch.object(lan,'probe'):
            lan.healthy(self.rows,1053)
            with self.assertRaises(ValueError):lan.healthy(self.rows,1054)

if __name__=='__main__':unittest.main()
