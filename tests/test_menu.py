"""Test the macOS flow with a local substitute that never runs SSH."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import ucg


@unittest.skipUnless(shutil.which("bash"), "Bash required")
class Assistant(unittest.TestCase):
    def menu(self, lines):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            shutil.copyfile(ucg.ROOT/"UCG-Fiber.command",root/"wizard")
            shutil.copyfile(ucg.ROOT/"compat.py",root/"compat.py")
            (root/"ucg.py").write_text(
                "import json,sys\nwith open('log', 'a') as f: print(json.dumps(sys.argv[1:]), file=f)\n")
            (root/"log").touch()
            proc=subprocess.run(["bash","wizard"],input="\n".join(["10.77.0.1","2222",*lines,"0",""]),
                                capture_output=True,text=True,cwd=root,timeout=12)
            self.assertEqual(proc.returncode,0,proc.stderr)
            return [json.loads(e) for e in (root/"log").read_text().splitlines()]

    def test_only_preview_without_confirmation(self):
        actions=self.menu(["3","","10.77.1.33","2","2","","cancel"])
        self.assertEqual(len(actions),1)
        self.assertEqual(actions[0][:7],["--host","10.77.0.1","--ssh-port","2222","--apps","adguard","plan"])
        self.assertIn("--dns-from",actions[0])
        self.assertIn("auto",actions[0])

    def test_preview_install_multi_lan(self):
        actions=self.menu(["3","10.77.0.1/23","10.77.1.33","3","172.22.9.33/27","","2",
                           "10.77.1.5","INSTALL","n"])
        self.assertEqual([x[6] for x in actions],["plan","install"])
        self.assertEqual(actions[0][7:],actions[1][7:])
        for item in ["--extra-lan","172.22.9.33/27","--four-lists","--upstream","10.77.1.5"]:
            self.assertIn(item,actions[1])

    def test_tailscale_controls(self):
        actions=self.menu(["5","1","lab-gateway","5","4","10.77.0.0/23","ADVERTISE","5","5","REMOVE"])
        self.assertEqual([x[4:] for x in actions],[["login","--hostname","lab-gateway"],
            ["routes","--allow-incoming","--subnet","10.77.0.0/23","--exit-node"],["routes"]])

    def test_reject_maintenance_changes(self):
        self.assertEqual(self.menu(["8","no","10","cancel","11","no"]),[])

