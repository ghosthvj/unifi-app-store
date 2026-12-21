"""Ejecuta la selección de versión en directorios temporales sin usar un gateway."""
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import unittest
from unittest.mock import patch

import ucg


class SwitchTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.old='rel.Old12345'
        self.new='rel.New12345'
        self.current=self.root/'current'
        self.slot=self.root/'.next'
        self.current.symlink_to(self.old)
        for rel in (self.old,self.new):
            folder=self.root/rel
            folder.mkdir()
            (folder/'manage').write_text('#!/bin/bash\n# ucg-fiber-tools v1\n')
            (folder/'SHA256SUMS').write_text('test\n')
        program=(ucg.GATEWAY/'manage').read_text()
        functions=program[program.index('check_switch_slot() {'):program.index('verify_release() {')]
        helpers='\n'.join(line for line in program.splitlines() if line.startswith(('die() {','owned() {','SIG=')))
        self.code='set -eu\nD=$1\nC=$D/current\n'+helpers+'\n'+functions

    def switch(self,rel,*,fail=False,wrong_move=False):
        # Linux uses real coreutils. BSD lacks -T. Both cases run the same
        # manager functions and test final paths on an actual filesystem.
        code=self.code
        if sys.platform=='darwin':
            code+="""
ln() { [[ $1 == -sT && ! -e $3 && ! -L $3 ]] || exit 12; command ln -s "$2" "$3"; }
mv() { [[ $1 == -Tf ]] || exit 13; "$PY" -IBc 'import sys,os;os.replace(*sys.argv[1:])' "$2" "$3"; }
"""
        if wrong_move:
            code+='\nmv() { :; }\n'
        r=sp.run(['bash','-c',code+'\nlink_release "$2"\n','test',str(self.root),rel],
                 env={'PATH':'/usr/bin:/bin','PY':sys.executable},cwd=self.root,capture_output=True,text=True)
        self.assertEqual(r.returncode!=0,fail,r.stderr)
        return r

    def test_move(self):
        self.switch(self.new)
        self.assertEqual(os.readlink(self.current),self.new)
        self.assertFalse(self.slot.is_symlink())

    def test_staged_candidate_never_selected_by_repair(self):
        self.slot.symlink_to(self.new)
        self.switch(self.old)
        self.assertEqual(os.readlink(self.current),self.old)
        self.assertEqual(sorted(x.name for x in (self.root/self.new).iterdir()),['SHA256SUMS','manage'])
        self.assertFalse(self.slot.is_symlink())

    def test_another_interruption_during_restore(self):
        self.switch(self.new)
        self.slot.symlink_to(self.old)
        self.switch(self.old)
        self.assertEqual(os.readlink(self.current),self.old)
        self.assertFalse((self.root/self.old/self.old).is_symlink())

    def test_refuse_non_link(self):
        self.slot.write_text('private')
        self.switch(self.new,fail=True)
        self.assertEqual(os.readlink(self.current),self.old)
        self.assertEqual(self.slot.read_text(),'private')

    def test_refuse_unrelated_link(self):
        for target in ('rel.Missing','../rel.Out','current','/','rel.Foreign'):
            with self.subTest(target=target):
                if target=='rel.Foreign':
                    p=self.root/target
                    p.mkdir()
                    (p/'manage').write_text('not ours')
                    (p/'SHA256SUMS').touch()
                self.slot.symlink_to(target)
                self.switch(self.new,fail=True)
                self.assertEqual(os.readlink(self.slot),target)
                self.assertEqual(os.readlink(self.current),self.old)
                self.slot.unlink()

    def test_refuse_link_to_directory_in_place_of_release(self):
        (self.root/'rel.Copy').symlink_to(self.new)
        self.switch('rel.Copy',fail=True)
        self.assertEqual(os.readlink(self.current),self.old)

    def test_incomplete_move_is_detected(self):
        self.assertIn('versión activa',self.switch(self.new,fail=True,wrong_move=True).stderr)
        self.assertEqual(os.readlink(self.current),self.old)
        self.switch(self.old)
        self.assertFalse(self.slot.is_symlink())

    def test_bundled_repair_does_not_call_previous_manager(self):
        for ssh in ([],['ssh','local-tester']):
            with self.subTest(local=not ssh),patch.object(ucg.sp,'run') as command:
                ucg.execute(ssh,'repair')
                argv=command.call_args.args[0]
                self.assertIn('bash -s -- repair',' '.join(argv))
                self.assertEqual(command.call_args.kwargs['input'],(ucg.GATEWAY/'manage').read_bytes())
                self.assertTrue(command.call_args.kwargs['check'])
