"""No SSH or internet access. Run python3 -m unittest discover -s tests."""
from pathlib import Path
import configparser
import hashlib
import io
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import ucg


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.home = ucg.lan("10.55.1.1/24")

    def test_allowed(self):
        self.assertEqual(ucg.source("10.55.1.17", self.home), "10.55.1.17/32")
        self.assertEqual(ucg.source("10.55.1.0/24", self.home), "10.55.1.0/24")

    def test_disallowed(self):
        for addr in ("10.55.1.1", "10.55.1.0", "10.55.1.255", "10.55.0.0/23",
                     "10.55.2.1", "0.0.0.0/0", "10.55.1.6/24", "::1", "10.55.1.3;exit"):
            with self.subTest(addr=addr), self.assertRaises(ValueError):
                ucg.source(addr, self.home)

    def test_private_gateway_only(self):
        for addr in ("1.1.1.1/24", "10.0.0.1/7", "192.168.10.0/24", "127.0.0.1/24"):
            with self.subTest(addr=addr), self.assertRaises(ValueError):
                ucg.lan(addr)

    def test_announcements(self):
        self.assertEqual(ucg.advertised([]), "")
        self.assertEqual(ucg.advertised(["10.2.0.0/24", "172.16.0.1/32"]),
                         "10.2.0.0/24,172.16.0.1/32")
        for addr in ("10.2.0.5/24", "1.1.1.1", "0.0.0.0/0", "10.0.0.0/8"):
            with self.subTest(addr=addr), self.assertRaises(ValueError):
                ucg.advertised([addr])

    def test_reject_before_ssh(self):
        with patch.object(ucg.sp, "run") as run:
            for args in (["routes", "--exit-node"],
                         ["routes", "--subnet", "10.1.0.0/24"],
                         ["--host", "1.1.1.1", "doctor"],
                         ["login", "--hostname", "Router;foo"],
                         ["install", "--panel-from", "192.168.1.15"],
                         ["install", "--local-dns"],
                         ["install", "--lan", "10.55.1.1/24", "--panel-from", "10.55.1.2"],
                         ["install", "--lan", "192.168.1.1/24", "--panel-from", "0"],
                         ["exercise", "--lan", "192.168.1.1/24", "--panel-from", "192.168.1.0/24", "--lists", "."],
                         ["dns-on", "--lan", "10.55.1.1/24", "--from", "10.55.3.2"]):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    ucg.main(args)
            run.assert_not_called()

    def test_trial(self):
        trial = ucg.config("hash", trial=True)
        for part in (b"127.0.0.1:13000", b"port: 1053", b"filters: []",
                     b"ucg-allow.test", b"dns-healthcheck.test", b"dhcp:\n  enabled: false"):
            self.assertIn(part, trial)
        self.assertNotIn(b"0.0.0.0", trial)
        self.assertIn("PrivateNetwork=yes", (ucg.GATEWAY / "manage").read_text())

    def test_config(self):
        config = ucg.config("hash", self.home, zones=["home.example=10.55.1.10"])
        self.assertIn(b"[/home.example/]10.55.1.10", config)
        self.assertIn(b"10.55.1.0/24", config)
        self.assertNotIn(b"ucg-allow.test", config)
        self.assertNotIn(b"0.0.0.0", config)
        for val in ("test.home=1.1.1.1", "test.home=10.55.1.1", "bad/url=10.55.1.4"):
            with self.assertRaises(ValueError):
                ucg.config("x", self.home, zones=[val])

    def test_ssh_panel_is_local(self):
        with patch.object(ucg.sp, "run") as run:
            ucg.main(["panel"])
            argv = run.call_args.args[0]
            self.assertIn("127.0.0.1:13000:127.0.0.1:13000", argv)
            self.assertIn("ExitOnForwardFailure=yes", argv)

    def test_tailscale_userspace(self):
        unit = (ucg.GATEWAY / "tailscale.service").read_text()
        self.assertIn("--tun=userspace-networking", unit)
        self.assertIn("\nCapabilityBoundingSet=\n", unit)
        self.assertNotIn("CAP_NET_ADMIN", unit)

    def test_lan_panel_with_private_dns(self):
        facts = ucg.Facts("arm64", {"192.168.1.1/24": ["br0"]}, set(), False, zones={"br0":"UBIOS_LAN_LOCAL_USER"})
        with tempfile.TemporaryDirectory() as d, patch.object(ucg, "CACHE", Path(d)), \
                patch.object(ucg, "execute", return_value=facts), patch.object(ucg, "credentials", return_value="hash"), \
                patch.object(ucg, "package") as package, patch.object(ucg, "upload"):
            ucg.main(["install", "--lan", "192.168.1.1/24", "--panel-from", "192.168.1.15",
                      "--four-lists", "--local-dns"])
        self.assertEqual(package.call_args.kwargs["panel"], ("192.168.1.1/24", "192.168.1.15/32"))
        self.assertIsNone(package.call_args.args[2])
        body = package.call_args.args[1]
        self.assertNotIn(b"192.168.1.1", body)
        self.assertNotIn(b"ucg-allow.test", body)
        self.assertIn(b"file_enabled: false", body)
        for i in [1, 24, 5, 33]:
            self.assertIn(f"filter_{i}.txt".encode(), body)

    def test_exercise_stays_private(self):
        body = ucg.config("hash", trial=True, exercise=True)
        self.assertIn(b"https://127.0.0.1:5533/dns-query", body)
        self.assertIn(b'bind_hosts: ["127.0.0.1"]', body)
        self.assertNotIn(b"https://1.1.1.1", body)
        script = (ucg.GATEWAY / "exercise").read_text()
        for token in ("PrivateNetwork=yes", "RuntimeMaxSec", "uninstall purge", "UNITS=/run/systemd/system"):
            self.assertIn(token, script)

    def test_tailscale_arguments(self):
        with patch.object(ucg, "execute") as execute:
            ucg.main(["login", "--hostname", "test-router"])
            self.assertEqual(execute.call_args.args[2], ["test-router"])
            ucg.main(["routes", "--subnet", "10.4.0.0/24", "--exit-node", "--allow-incoming"])
            self.assertEqual(execute.call_args.args[2], ["10.4.0.0/24", "true"])
            ucg.main(["routes"])
            self.assertEqual(execute.call_args.args[2], ["", "false"])

    def test_dns_rules_follow_adguard_process_exit(self):
        # Both the single-scope and multi-LAN conditions are valid systemd keys.
        config = configparser.ConfigParser(interpolation=None, strict=False)
        config.read(ucg.GATEWAY / "dns.service", encoding="utf-8")
        for key in ("BindsTo", "After", "PartOf"):
            self.assertIn("ucgf-adguard.service", config["Unit"][key].split())
        self.assertIn("ucgf-adguard.service", config["Install"]["WantedBy"].split())
        self.assertEqual(config["Service"]["ExecStopPost"], "/data/ucg-fiber/current/manage clear")

    def test_https_socket_follows_adguard(self):
        config = configparser.ConfigParser(interpolation=None)
        config.read(ucg.GATEWAY / "panel.socket", encoding="utf-8")
        self.assertIn("ucgf-adguard.service", config["Unit"]["BindsTo"].split())
        self.assertIn("ucgf-adguard.service", config["Unit"]["After"].split())

    def test_adguard_template_preserves_known_fallback_limits(self):
        unit=configparser.ConfigParser(interpolation=None)
        unit.read(ucg.GATEWAY/"adguard.service",encoding="utf-8")
        self.assertEqual(unit["Service"]["MemoryMax"],"230M")
        self.assertEqual(unit["Service"]["Environment"],"GOMEMLIMIT=200MiB")

    def test_https_socket_only_enabled_by_interface(self):
        config = configparser.ConfigParser(interpolation=None)
        config.read(ucg.GATEWAY / "panel.socket", encoding="utf-8")
        targets = set(config["Install"]["WantedBy"].split())
        self.assertEqual(targets, {"@DEVICEUNIT@"})

    def test_https_binary(self):
        ucg.verified(ucg.ROOT / "helper" / "ucg-arm64", ucg.HELPER_SHA)
        socket = (ucg.GATEWAY / "panel.socket").read_text()
        self.assertIn("BindToDevice=@DEV@", socket)
        self.assertIn("ListenStream=@ADDR@:@HTTPS@", socket)


class BundleTests(unittest.TestCase):
    def test_new_archive_verified_before_rename_and_cache_rechecked(self):
        def download(args,check):
            self.assertIn('--max-filesize',args)
            Path(args[args.index('-o')+1]).write_bytes(b'archive')
        sources={'app.tgz':('https://example.test/vendor',hashlib.sha256(b'archive').hexdigest(),{})}
        with tempfile.TemporaryDirectory() as tmp,patch.object(ucg,'CACHE',Path(tmp)), \
                patch.object(ucg,'selected_sources',return_value=sources),patch.object(ucg,'report'), \
                patch.object(ucg.sp,'run',side_effect=download) as curl, \
                patch.object(ucg,'verified',wraps=ucg.verified) as check:
            ucg.fetch()
            check.assert_called_once()
            (Path(tmp)/'app.tgz').write_bytes(b'corrupt')
            with self.assertRaisesRegex(ValueError,'SHA-256'):
                ucg.fetch()
            curl.assert_called_once()

    def test_pins(self):
        for url, pin, _ in ucg.SOURCES.values():
            self.assertRegex(pin, r"^[0-9a-f]{64}$")
            self.assertTrue(url.startswith("https://"))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "pkg"
            p.write_bytes(b"abc")
            ucg.verified(p, hashlib.sha256(b"abc").hexdigest())
            p.write_bytes(b"def")
            with self.assertRaises(ValueError):
                ucg.verified(p, hashlib.sha256(b"abc").hexdigest())

    def test_package_rejects_non_arm64_and_links(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            for kind in (tarfile.SYMTYPE, tarfile.REGTYPE):
                pkg = base / "fake.tgz"
                with tarfile.open(pkg, "w:gz") as t:
                    m = tarfile.TarInfo("fake")
                    m.type = kind
                    t.addfile(m, io.BytesIO())
                pin = hashlib.sha256(pkg.read_bytes()).hexdigest()
                sources = {pkg.name: ("https://unused.invalid", pin, {"tailscale": "fake"})}
                with patch.object(ucg, "CACHE", base), patch.object(ucg, "SOURCES", sources):
                    with self.assertRaises(ValueError):
                        ucg.package(base / "out.tgz")


if __name__ == "__main__":
    unittest.main()
