"""Install one app at a time using temporary releases, with no gateway or account."""
import contextlib
import io
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile
import unittest
from unittest.mock import patch

import ucg
import wizard
import router
from gateway import updates


def site(app):
    return ucg.Facts('arm64', {'10.73.0.1/24':['br0']}, set(), True, apps=app,
                     zones={'br0':'UBIOS_LAN_LOCAL_USER'},peer='10.73.0.2',updates=True,can_add=True)


class AdditionMenu(unittest.TestCase):
    def test_only_missing_apps_are_offered(self):
        for old,new in [('adguard','tailscale'),('tailscale','adguard')]:
            data=site(old)
            self.assertEqual(wizard.available_apps(data),[new,'movistar','stopliga'])
            with patch('builtins.input',return_value='1'),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(wizard.choose_addition(data),new)
            data.can_add=False
            self.assertFalse(wizard.available_apps(data))
            data.can_add=True
            data.custom=True
            self.assertFalse(wizard.available_apps(data))
            data.custom=False
            data.gateway_python=False
            self.assertFalse(wizard.available_apps(data))
        for index,app in enumerate(('movistar','stopliga'),1):
            with patch('builtins.input',return_value=str(index)),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(wizard.choose_addition(site('both')),app)
        self.assertEqual(wizard.available_apps(site('adguard+movistar+tailscale')),['stopliga'])
        self.assertFalse(wizard.available_apps(site('adguard+movistar+stopliga+tailscale')))
        for profile in ('adguard','tailscale'):
            with patch('builtins.input',return_value='2' if profile=='adguard' else '1'),contextlib.redirect_stdout(io.StringIO()) as view:
                wizard.main(['--demo-menu',profile])
            self.assertIn('Option · Install '+ucg.REGISTRY.label('tailscale' if profile=='adguard' else 'adguard'),view.getvalue())

    def test_existing_installation_keeps_the_first_app(self):
        for old,new in [('adguard','tailscale'),('tailscale','adguard')]:
            with self.subTest(old=old),tempfile.TemporaryDirectory() as tmp:
                result=site(old)
                calls=[]
                def execute(argv,connection):
                    calls.append(argv[4:])
                    self.assertEqual(argv[3],new)
                    if argv[4]=='ts-info':
                        return wizard.initial_node()
                    return result
                with patch.object(router,'D',Path(tmp)),patch.object(ucg,'execute',return_value=result), \
                     patch.object(ucg,'main',side_effect=execute),patch.object(router,'apply_dns') as dns, \
                     patch.object(wizard,'wizard_status'),patch.object(wizard,'ensure_link'), \
                     patch('builtins.input',side_effect=['2' if new=='tailscale' else '1','1','1']),contextlib.redirect_stdout(io.StringIO()) as view:
                    router.wizard()
                actions=[c[0] for c in calls]
                self.assertEqual(actions[:3],['plan','trial','add'])
                self.assertIn('--repeat',calls[1])
                self.assertNotIn('updates-on',actions)
                self.assertNotIn('manager-on',actions)
                self.assertNotIn('Automatic updates · On for',view.getvalue())
                self.assertNotIn('login',actions)
                self.assertEqual(dns.call_count,int(new=='adguard'))
                self.assertEqual(view.getvalue().count('App setup'),1)
                self.assertIsNone(ucg.generated_password)

    def test_cancel_before_downloading(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(router,'D',Path(tmp)), \
             patch.object(ucg,'execute',return_value=site('adguard')),patch.object(ucg,'main') as cli, \
             patch('builtins.input',side_effect=['2','1','no']),contextlib.redirect_stdout(io.StringIO()):
            router.wizard()
            self.assertEqual([x.args[0][4] for x in cli.call_args_list],['plan'])

    def test_offline_menu_can_plan_an_app_without_replacing_the_installer(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(router,'D',Path(tmp)), \
             patch.object(ucg,'execute',return_value=site('tailscale')),patch.object(ucg,'main') as cli, \
             patch('builtins.input',side_effect=['1','1','no']),patch.object(router.sp,'run') as download, \
             contextlib.redirect_stdout(io.StringIO()):
            router.wizard(True)
            download.assert_not_called()
            self.assertEqual([x.args[0][4] for x in cli.call_args_list],['plan'])

    def test_legacy_manager_downloads_matching_catalog_for_first_addition(self):
        for old,new in (('both','movistar'),('both','stopliga'),('adguard','tailscale'),('tailscale','adguard')):
            with self.subTest(old=old,new=new),tempfile.TemporaryDirectory() as tmp:
                ui=Path(tmp)/'current/ui'
                (ui/'gateway').mkdir(parents=True)
                if new == 'stopliga':
                    # The 1.6 updater only stages templates known to its own catalog.
                    for name in ucg.APP_TEMPLATES['movistar']:
                        (ui/'gateway'/name).write_text('previous catalog')
                (ui/'install.sh').write_text('fixture')
                with patch.object(router,'D',Path(tmp)),patch.object(ucg,'ROOT',ui), \
                     patch.object(ucg,'execute',return_value=site(old)),patch.object(ucg,'main') as cli, \
                     patch.object(router.sp,'run') as download,contextlib.redirect_stdout(io.StringIO()):
                    router.wizard(True,add=new)
                    download.assert_called_once_with(['bash',str(ui/'install.sh'),'--add',new],check=True)
                    cli.assert_not_called()

    def test_duplicate_or_combined_addition_refused_before_download(self):
        for selection in ('both','adguard'):
            with patch.object(ucg,'execute',return_value=site('adguard')),patch.object(ucg,'fetch') as fetch:
                with self.assertRaises(ValueError):
                    ucg.main(['--apps',selection,'add'])
                fetch.assert_not_called()


class Transaction(unittest.TestCase):
    """Run the actual Bash transaction with simulated systemd and network checks."""
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.data=self.root/'data'
        self.data.mkdir()
        (self.data/'owner').write_text('# ucg-fiber-tools v1\n')
        (self.data/'enabled').touch()
        (self.root/'units').mkdir()
        self.old=self.data/'rel.first'
        self.incoming=self.root/'incoming'
        self.current=self.data/'current'

    def release(self,base,app):
        base.mkdir()
        (base/'ui').mkdir()
        version='AdGuard Home v1.2.3' if app=='adguard' else 'Tailscale 1.110.0'
        (base/'versions').write_text('UniFi Gateway '+ucg.VERSION+' · arm64 · '+version+'\n')
        (base/'architecture').write_text('arm64\n')
        (base/'components').write_text(app+'\n')
        for f in ('manage','open','updates.py'):
            shutil.copyfile(ucg.GATEWAY/f,base/f)
        for f in ('install.sh','compat.py'):
            shutil.copyfile(ucg.ROOT/f,base/'ui'/f)
        for name in updates.NAMES[app]:
            (base/name).write_text('#!/bin/sh\nexit 0\n')
            (base/name).chmod(0o700)
        extra_files={'adguard':['ucg-helper','adguard.service','dns.service','panel.service','panel.socket','lan.py'],
                     'tailscale':['tailscale.service','ts_options.py']}
        for f in extra_files[app]:(base/f).write_text('fixture')
        updates.refresh_manifest(base,sorted(str(p.relative_to(base)) for p in base.rglob('*') if p.is_file()))

    def prepare(self,old):
        new='tailscale' if old=='adguard' else 'adguard'
        self.release(self.old,old)
        self.release(self.incoming,new)
        (self.incoming/'existing-apps').write_text(old+'\n')
        self.current.symlink_to(self.old.name)
        name='ts/tailscaled.state' if old=='tailscale' else 'agh/AdGuardHome.yaml'
        self.original=self.data/name
        self.original.parent.mkdir()
        self.original.write_text('keep original settings\n')
        if new=='adguard':
            (self.incoming/'init.yaml').write_text('new settings\n')
            (self.incoming/'ports.conf').write_text('2053 21000 21443\n')
        return new

    def execute(self,mode):
        source=(ucg.GATEWAY/'manage').read_text()
        # Definitions only. Make all external operations local to this test.
        body=source.split('\ncase "${1:-}" in\n    trial|exercise|',1)[0]
        self.assertNotIn('\n    add) lock;',body)
        body+='\n'+r"""
D=$1/data
C=$D/current
UNITS=$1/units
HOOK=$1/hook
ARCH=arm64
MODE=$2
preflight(){ :; }
check_ports(){ :; }
check_addresses(){ :; }
systemctl(){ echo "$*" >>"$D/events"; }
connectivity(){ echo 'UCG_LINK=yes yes routes nameservers'; }
restore_units(){
    echo "start $APPS" >>"$D/events"
    if [[ $MODE == crash ]]; then trap - EXIT; exit 93; fi
    if [[ $MODE == fail ]]; then die 'simulated failure'; fi
}
check(){ echo "check $APPS" >>"$D/events"; }
python3(){
    if [[ $3 == without ]]; then
        "$PY" -IBc 'import sys;from pathlib import Path;sys.path.insert(0,str(Path.cwd()/"ui"));sys.path.insert(0,str(Path.cwd()));import updates;updates.without_app(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]))' "$C" "$4" "$5"
        return
    fi
    [[ $1 == -IB && $2 == ./updates.py && $3 == extend ]] || return 42
    "$PY" -IBc 'import sys;from pathlib import Path;sys.path.insert(0,str(Path.cwd()/"ui"));sys.path.insert(0,str(Path.cwd()));import updates;updates.extend(Path(sys.argv[1]),Path.cwd(),Path(sys.argv[2]))' "$C" "$4"
}
"""
        if sys.platform=='darwin':
            body+=r"""
# Apple Bash 3 treats empty arrays as unbound even after assignment.
set +u
ln(){ [[ $1 == -sT ]] || exit 12; command ln -s "$2" "$3"; }
mv(){
    if [[ $1 == -T || $1 == -Tf ]]; then
        "$PY" -IBc 'import os,sys;os.replace(*sys.argv[1:])' "$2" "$3"
    else command mv "$@"; fi
}
sha256sum(){ command shasum -a 256 -c SHA256SUMS >/dev/null; }
"""
        body+='\nif [[ $MODE == remove-* ]]; then load_apps "$C"; remove_app "${MODE#remove-}" both; elif [[ $MODE == cleanup ]]; then load_apps "$C"; uninstall purge; elif [[ $MODE == repair ]]; then undo_addition; else load_apps "$PWD"; add_application; fi\n'
        return sp.run(['bash','-c',body,'test',str(self.root),mode],env={'PY':sys.executable},
                      cwd=self.incoming,capture_output=True,text=True,timeout=20)

    def test_remove_adguard_only(self):
        self.remove_single('tailscale')

    def test_remove_tailscale_only(self):
        self.remove_single('adguard')

    def remove_single(self,keep):
        app=self.prepare(keep)
        result=self.execute('success')
        self.assertEqual(result.returncode,0,result.stderr)
        result=self.execute('remove-'+app)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual((self.current/'components').read_text().strip(),keep)
        self.assertEqual(self.original.read_text(),'keep original settings\n')
        files=updates.inventory(self.current)
        self.assertNotIn('tsdns.py',files)
        self.assertNotIn(updates.NAMES[app][0],files)
        self.assertFalse((self.data/('ts' if app=='tailscale' else 'agh')).exists())
        self.assertFalse((self.data/'pending').exists())
        result=self.execute('cleanup')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertFalse(self.data.exists())

    def test_adguard_then_tailscale(self):
        self.success('adguard')
        self.assertTrue((self.old/'ucg-helper').samefile(self.current/'ucg-helper'))

    def test_running_dashboard_survives_add_and_remove(self):
        self.prepare('adguard')
        with (self.current/'ucg-helper').open('rb') as live:
            for operation in ('success','remove-tailscale'):
                result=self.execute(operation)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertTrue(os.path.samestat(os.fstat(live.fileno()),(self.current/'ucg-helper').stat()))
                updates.inventory(self.current)

    def test_cannot_preserve_dashboard_leaves_first_app_untouched(self):
        self.prepare('adguard')
        target=self.root/'next'
        target.mkdir()
        with patch.object(updates.os,'link',side_effect=OSError('link failed')):
            with self.assertRaisesRegex(OSError,'link failed'):
                updates.extend(self.current,self.incoming,target)
        self.assert_restored()

    def test_tailscale_then_adguard(self):
        self.success('tailscale')

    def success(self,old):
        new=self.prepare(old)
        result=self.execute('success')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual((self.current/'components').read_text().strip(),'both')
        self.assertEqual(self.original.read_text(),'keep original settings\n')
        self.assertFalse(updates.RETIRED_FILES.intersection(updates.inventory(self.current)))
        self.assertEqual(updates.versions((self.current/'versions').read_text()),
                         {'adguard':'1.2.3','tailscale':'1.110.0'})
        self.assertEqual((self.data/'events').read_text().splitlines(),['start '+new,'check '+new])
        self.assertFalse((self.data/'pending').exists())
        self.assertFalse((self.data/'autoupdate').exists())
        self.assertFalse((self.data/'manager-auto').exists())

    def test_fail_after_switch(self):
        self.prepare('adguard')
        result=self.execute('fail')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('simulated failure',result.stderr)
        self.assertFalse((self.data/'ts').exists())
        self.assert_restored()

    def test_repair_after_power_loss(self):
        self.prepare('tailscale')
        result=self.execute('crash')
        self.assertEqual(result.returncode,93,result.stderr)
        self.assertTrue((self.data/'pending/addition').exists())
        result=self.execute('repair')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertFalse((self.data/'agh').exists())
        self.assertFalse((self.data/'ports.conf').exists())
        self.assert_restored()

    def assert_restored(self):
        self.assertEqual(os.readlink(self.current),self.old.name)
        self.assertFalse((self.data/'pending').exists())
        self.assertEqual(self.original.read_text(),'keep original settings\n')
        updates.inventory(self.current)

    def test_unmanaged_state_blocks_addition(self):
        self.prepare('adguard')
        (self.data/'ts').mkdir()
        (self.data/'ts/private').write_text('keep')
        result=self.execute('success')
        self.assertNotEqual(result.returncode,0)
        self.assertIn('Existing data',result.stderr)
        self.assertEqual((self.data/'ts/private').read_text(),'keep')
        self.assert_restored()

    def test_changed_selection_and_modified_release_are_rejected(self):
        self.prepare('adguard')
        target=self.root/'out'
        target.mkdir()
        (self.incoming/'existing-apps').write_text('both')
        with self.assertRaisesRegex(ValueError,'Apps changed'):
            updates.extend(self.old,self.incoming,target)
        (self.incoming/'existing-apps').write_text('adguard')
        (self.incoming/'tailscale').write_text('modified')
        with self.assertRaisesRegex(ValueError,'modified'):
            updates.extend(self.old,self.incoming,target)
        self.assert_restored()
