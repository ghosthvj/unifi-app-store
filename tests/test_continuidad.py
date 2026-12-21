"""Actualizaciones compatibles, selección de rutas y caducidad sin utilizar una cuenta."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from gateway import ts_options as ts, updates as up
from test_options import prefs

class SafeRelease(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.old=Path(tmp.name)/'installed'
        self.new=Path(tmp.name)/'target'
        self.names=['architecture','components','manage','versions','updates.service','on-boot','abrir',
            'tailscale','tailscaled','tailscale.service','ts_options.py','AdGuardHome','ucg-helper',
            'adguard.service','dns.service','panel.socket','panel.service','lan.py','updates.py','ui/router.py']
        for d,tag in [(self.old,'1.4.0'),(self.new,'1.4.1')]:
            (d/'ui').mkdir(parents=True)
            for name in self.names:(d/name).write_text(name)
            (d/'versions').write_text('UniFi Gateway '+tag+' · arm64 · AdGuard Home v1.0.3 · Tailscale 1.106.6')
            up.refresh_manifest(d,self.names)
    def replace(self,name,value):
        (self.new/name).write_text(value)
        up.refresh_manifest(self.new,self.names)
    def test_only_ui_and_check_programs(self):
        for name in ('ui/router.py','manage','updates.py','ts_options.py','abrir'):
            self.replace(name,'checked change')
            self.assertTrue(up.menu_only(self.old,self.new),name)
    def test_service_changes_need_restart(self):
        for name in ('tailscaled','tailscale','AdGuardHome','ucg-helper','components','architecture','lan.py',
                     'adguard.service','tailscale.service','updates.service','dns.service','panel.socket','panel.service','on-boot'):
            self.replace(name,'different')
            self.assertFalse(up.menu_only(self.old,self.new),name)
            self.replace(name,name)
    def test_vendor_version_change(self):
        self.replace('versions',(self.new/'versions').read_text().replace('1.106.6','1.106.8'))
        self.assertFalse(up.menu_only(self.old,self.new))
    def test_prevent_manager_downgrade(self):
        self.assertFalse(up.menu_only(self.new,self.old))
        with self.assertRaisesRegex(ValueError,'anterior'):up.retain_newer(self.new,self.old)
    def test_reject_partial_manifest(self):
        up.refresh_manifest(self.new,[n for n in self.names if n!='tailscaled'])
        self.assertFalse(up.menu_only(self.old,self.new))
        up.refresh_manifest(self.old,[n for n in self.names if n!='tailscaled'])
        self.assertFalse(up.menu_only(self.old,self.new))
    def test_untracked_change(self):
        (self.old/'tailscaled').write_text('unexpected change')
        with self.assertRaisesRegex(ValueError,'alterado'):up.menu_only(self.old,self.new)
    def test_malformed_status(self):
        status=self.old/'last-update.json'
        with patch.object(up,'D',self.old):
            for bad in ('{','[]','{}','{"time":true}', '{"time":5,"ok":"yes"}','{"time":-1,"ok":true}'):
                status.write_text(bad)
                self.assertEqual(up.last(),{})
            entry={'time':100,'ok':True,'summary':'correcto'}
            status.write_text(json.dumps(entry))
            self.assertEqual(up.last(),entry)
    def test_exact_deadlines(self):
        for span,ok in ((86400,True),(3600,False)):
            data={'time':50,'ok':ok}
            self.assertEqual(up.remaining(50.5,data),span)
            self.assertEqual(up.remaining(span+49.95,data),1)
            self.assertEqual(up.remaining(span+50,data),0)
            self.assertEqual(up.remaining(40,data),0)
        for obj in [True,None,[],{'time':False,'ok':True},{'time':0,'ok':'x'}]:
            self.assertTrue(up.due(45,obj))

class Routing(unittest.TestCase):
    def test_both_connector_formats(self):
        for k,v in [('AdvertiseConnector',True),('AppConnector',{'Advertise':True}),('AppConnector','unknown'),
                    ('AppConnector',{'Advertise':'false'}),('NetfilterMode',False)]:
            self.assertFalse(ts.public('Running',prefs(**{k:v}))['protected'])
        self.assertTrue(ts.public('Running',prefs(AppConnector={'Advertise':False}))['protected'])
    def test_report_active_and_fallback(self):
        status={'BackendState':'Running','Self':{'Online':True,'ExitNodeOption':True,
               'PrimaryRoutes':['10.24.0.0/23'],'KeyExpiry':'2099-01-01','ID':'DO_NOT_PRINT'},
               'Peer':{'NOT_IN_REPORT':{'Online':True}}}
        options=prefs(ShieldsUp=False,AdvertiseRoutes=['10.24.0.0/23','192.168.0.0/24','0.0.0.0/0','::/0'])
        with contextlib.redirect_stdout(io.StringIO()) as out,patch.object(ts,'ts',side_effect=[json.dumps(status),json.dumps(options)]),patch.object(ts,'run',return_value=''):
            ts.report()
        txt=out.getvalue()
        self.assertIn('10.24.0.0/23 · principal',txt)
        self.assertIn('192.168.0.0/24 · sin confirmar',txt)
        self.assertIn('aprobada',txt)
        self.assertIn('No hay ruta IPv6',txt)
        self.assertIn('caducidad',txt)
        for marker in ('EXCLUDED','NOT_IN_REPORT','DO_NOT_PRINT'):self.assertNotIn(marker,txt)
    def test_report_no_false_confirmation(self):
        status={'BackendState':'Running','Self':{}}
        options=prefs(ShieldsUp=False,AdvertiseRoutes=['0.0.0.0/0','::/0'],AutoUpdate={'Apply':True})
        with contextlib.redirect_stdout(io.StringIO()) as out,patch.object(ts,'ts',side_effect=[json.dumps(status),json.dumps(options)]),patch.object(ts,'run',return_value='default dev eth0'):
            ts.report()
        self.assertNotIn('aprobada',out.getvalue())
        self.assertNotIn('No hay ruta IPv6',out.getvalue())
        self.assertIn('pendiente',out.getvalue())
        self.assertIn('actualizador',out.getvalue())
