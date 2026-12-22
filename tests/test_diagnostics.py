"""Run real identification functions with simulated system responses."""
import subprocess
import unittest
import shutil
import os

import ucg


@unittest.skipUnless(shutil.which("bash"), "Bash required")
class Identification(unittest.TestCase):
    def probe(self, **overrides):
        text = (ucg.GATEWAY / 'manage').read_text()
        block = text[text.index("platform() {"):text.index("check_units() {")]
        # Extract only read-only diagnostics. Simulate
        # root, Linux, /data and systemd without local privileges.
        block = (block.replace("$EUID", "0").replace("-d /data", "-d /")
                 .replace("-d /run/systemd/system", "-d /").replace("-w /data", "-w /tmp"))
        stub = r'''
set -eu
die() { echo "$*"; exit 1; }
log() { echo "$*"; }
need() { :; }
uname() { if [[ $1 == -m ]]; then echo "$CHIP"; else echo Linux; fi; }
ubnt-device-info() { if [[ $1 == model ]]; then echo "$MODEL"; else echo "$FW"; fi; }
dpkg-query() {
    if [[ $3 == "$PKG" ]]; then echo "$STATUS $NET";
    elif [[ $3 == unifi ]]; then echo "deinstall ok config-files 10.1.0"; else return 1; fi
}
systemctl() { echo "systemd ${SYSTEMD:-252}"; }
findmnt() { echo "$MOUNT_OPTS"; }
'''
        fake = dict(CHIP="aarch64", MODEL="UniFi Cloud Gateway Fiber", FW="6.0.19",
                    PKG="unifi-native", STATUS="install ok installed", NET="11.1.61-38169-1", MOUNT_OPTS="rw,noatime")
        fake.update(overrides)
        proc = subprocess.run(["bash","-s"], input=stub+block+"\nplatform\n", capture_output=True,
                              text=True, env={"PATH": os.environ["PATH"], **fake}, timeout=5)
        return proc.returncode, proc.stdout + proc.stderr

    def test_gateway_families(self):
        for m in ("UCG-Fiber", "Cloud Gateway Max", "UniFi Cloud Gateway Ultra","UDM-Pro",
                  "UniFi Dream Router 7","UniFi Express 7","Dream Machine SE", "UniFi Dream Wall","EFG"):
            rc,out=self.probe(MODEL=m)
            self.assertEqual(rc,0,out)

    def test_numeric_software_is_not_locked_to_the_reference(self):
        for fw,network in (("4.1.12","9.2.4"),("6.0.20.9221","1:12.0.6-44455-1"),
                           ("8.0.0-123","15.0.0")):
            rc,out=self.probe(FW=fw,NET=network)
            self.assertEqual(rc,0,out)
            self.assertIn("UniFi OS "+'.'.join(fw.split('-')[0].split('.')[:3]),out)
            self.assertIn("Network "+network.split(':')[-1].split('-')[0],out)

    def test_architecture(self):
        for chip,name in (("x86_64","amd64"),("armv7l","arm"),("armv8l","arm"),("aarch64","arm64")):
            rc,out=self.probe(CHIP=chip)
            self.assertEqual(rc,0,out)
            self.assertIn(f"Linux {name} ·",out)

    def test_package_variants(self):
        for pkg in ("unifi", "unifi-native", "unifi-network"):
            rc,out=self.probe(PKG=pkg,NET="1:11.1.61-49001-1",STATUS="hold ok installed")
            self.assertEqual(rc,0,out)

    def test_reject_incompatible(self):
        for override in (dict(CHIP="mips"),dict(MODEL="UniFi Switch 8"),dict(PKG="absent"),
                         dict(FW="6.0.x"),dict(SYSTEMD="242"),dict(FW=""),dict(NET="11.1..61"),
                         dict(NET=""),dict(NET="11.1.61-rc1"),dict(STATUS="deinstall ok config-files"),
                         dict(MOUNT_OPTS="ro"),dict(MOUNT_OPTS="rw,noexec,nosuid")):
            with self.subTest(**override):
                self.assertNotEqual(self.probe(**override)[0],0)

