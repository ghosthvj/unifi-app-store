"""Use the real menu entry point with a temporary installation and PATH."""
import hashlib
import os
from pathlib import Path
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch

import router
import ucg


class Shortcut(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve()
        self.data=self.base/'store'
        self.bin=self.base/'local/bin'
        self.link=self.bin/'unifistore'
        self.bin.mkdir(parents=True)
        self.bin.parent.chmod(0o755)
        self.bin.chmod(0o755)
        self.data.mkdir()
        (self.data/'enabled').touch()
        self.current=self.data/'current'
        self.target=self.current/'open'
        self.release('first')
        body=ucg.manager_source().decode().split('\ncase "${1:-}" in\n    trial|exercise|',1)[0]
        self.script=body.replace('/data/ucg-fiber',str(self.data)).replace(
            '/usr/local/bin/unifistore',str(self.link))
        self.assertNotIn('/usr/local/bin/unifistore',self.script)
        self.script+=r'''
PATH="$1:/usr/bin:/bin:/usr/sbin:/sbin"
# Report our temporary directories as root-owned. Keep real modes and inodes.
if [[ $(uname) == Darwin ]]; then
    stat() {
        case "$2" in
            '%u:%a') command stat -f '0:%Lp' "$3" ;;
            '%d:%i') command stat -f '%d:%i' "$3" ;;
            *) exit 83 ;;
        esac
    }
    ln() { [[ $1 == -sT ]] || exit 84; command ln -s "$2" "$3"; }
    sha256sum() { shasum -a 256 "$@"; }
else
    stat() {
        if [[ $2 == '%u:%a' ]]; then command stat -c '0:%a' "$3"
        else command stat "$@"; fi
    }
fi
'''
        self.path=str(self.bin)+':/usr/bin:/bin:/usr/sbin:/sbin'

    def release(self,label):
        release=self.data/('rel.'+label)
        (release/'ui').mkdir(parents=True)
        entry=release/'open'
        entry.write_text((ucg.GATEWAY/'open').read_text().replace('/data/ucg-fiber',str(self.data)))
        entry.chmod(0o700)
        (release/'ui/router.py').write_text(f'import sys\nprint("{label}",*sys.argv[1:])\n')
        (release/'SHA256SUMS').write_text(''.join(
            hashlib.sha256((release/n).read_bytes()).hexdigest()+'  '+n+'\n'
            for n in ('open','ui/router.py')))
        self.current.unlink(missing_ok=True)
        self.current.symlink_to(release.name)

    def run_manager(self,action='install_menu_link'):
        p=sp.run(['bash','-s','--',str(self.bin)],input=self.script+'\n'+action,
                 text=True,capture_output=True,timeout=10)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)

    def hint(self):
        with patch.object(router,'OFFLINE',self.target),patch.dict(os.environ,PATH=self.path):
            return router.reopen_command()

    def launch(self):
        return sp.run(['unifistore'],env=dict(os.environ,PATH=self.path),cwd=self.base,
                      text=True,capture_output=True,timeout=10)

    def test_command_follows_current_and_preserves_integrity_check(self):
        self.assertEqual(self.hint(),str(self.target))
        self.run_manager()
        self.assertEqual(self.hint(),'unifistore')
        original=self.link.lstat()
        self.assertEqual(self.launch().stdout.strip(),'first --installed')
        self.release('next')
        self.run_manager()
        self.assertEqual(self.link.lstat().st_ino,original.st_ino)
        self.assertEqual(self.launch().stdout.strip(),'next --installed')
        (self.current/'ui/router.py').write_text('print("unexpected")')
        self.assertNotEqual(self.launch().returncode,0)
        self.run_manager('remove_menu_link')
        self.assertFalse(self.link.is_symlink())

    def test_missing_link_restored_and_cleanup_is_idempotent(self):
        self.run_manager()
        self.link.unlink()
        self.run_manager()
        self.assertEqual(self.link.readlink(),self.target)
        self.run_manager('remove_menu_link; remove_menu_link')
        self.assertFalse(self.link.is_symlink())

    def test_uninstall_keep_restore_and_purge(self):
        (self.data/'owner').write_text('# ucg-fiber-tools v1\n')
        # Leave system units and the firewall alone, exercise the real data lifecycle.
        self.script+='\ndns_off(){ :; }\nremove_units(){ :; }\n'
        self.run_manager()
        self.assertTrue(self.link.is_symlink())
        self.run_manager('uninstall uninstall')
        self.assertFalse(self.link.is_symlink())
        self.assertTrue(self.target.exists())
        self.run_manager('touch "$D/enabled"; install_menu_link')
        self.assertEqual(self.launch().stdout.strip(),'first --installed')
        self.run_manager('uninstall purge')
        self.assertFalse(self.link.is_symlink())
        self.assertFalse(self.data.exists())

    def test_foreign_record_is_not_updated_or_followed(self):
        record=self.data/'.unifistore-link'
        original=self.base/'keep'
        original.write_text('other file\n')
        for create in (record.symlink_to,lambda p:os.link(p,record)):
            create(original)
            self.run_manager('install_menu_link; remove_menu_link')
            self.assertTrue(record.exists())
            self.assertEqual(original.read_text(),'other file\n')
            self.assertFalse(self.link.is_symlink())
            record.unlink()

    def test_existing_files_directories_and_links_are_never_claimed(self):
        for kind in ('file','dir','broken','same'):
            with self.subTest(kind=kind):
                if kind=='file':
                    self.link.write_text('leave me alone')
                    self.link.chmod(0o700)
                elif kind=='dir':self.link.mkdir()
                else:self.link.symlink_to(self.target if kind=='same' else 'missing')
                before=self.link.lstat()
                self.run_manager('install_menu_link; remove_menu_link')
                self.assertTrue(os.path.samestat(self.link.lstat(),before))
                if kind=='file':self.assertEqual(self.link.read_text(),'leave me alone')
                if kind!='same':self.assertEqual(self.hint(),str(self.target))
                if kind=='dir':self.link.rmdir()
                else:self.link.unlink()

    def test_replaced_link_not_deleted(self):
        self.run_manager()
        self.link.rename(self.bin/'original')
        self.link.symlink_to(self.target)
        self.run_manager('install_menu_link; remove_menu_link')
        self.assertEqual(self.link.readlink(),self.target)

    def test_another_command_on_path_is_not_shadowed(self):
        other=self.base/'unifistore'
        other.write_text('existing command')
        other.chmod(0o700)
        self.run_manager('PATH="$PATH:$D/.."; install_menu_link')
        self.assertFalse(self.link.is_symlink())

    def test_skip_trial_unsafe_directories_and_unwritable_firmware(self):
        for action in ('TEST=1','ln(){ return 1; }','chmod 777 "$1"'):
            self.run_manager(action+'; install_menu_link')
            self.assertFalse(self.link.is_symlink())
        self.bin.rmdir()
        self.bin.symlink_to(self.base)
        self.run_manager()
        self.assertFalse(self.link.is_symlink())
        self.bin.unlink()
        self.run_manager()
        self.assertFalse(self.bin.exists())

    def test_inactive_or_damaged_installation_keeps_fallback(self):
        (self.data/'enabled').unlink()
        self.run_manager()
        self.assertFalse(self.link.is_symlink())
        (self.data/'enabled').touch()
        self.target.write_text('modified')
        self.run_manager()
        self.assertFalse(self.link.is_symlink())
