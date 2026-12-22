"""Import, rejection and alternate networks. Never connects to a gateway."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import ucg
from profile_import import load_profile, merge, enabled_ids


def example():
    return dict(schema_version=35, users=[{"name":"old-admin","password":"do-not-copy"}],
                dns={"bind_hosts":["0.0.0.0"],"port":53,"cache_size":50000000,"upstream_dns":["10.20.1.1"]},
                dhcp={"enabled": True}, http={"address":"0.0.0.0:80"}, tls={"private_key":"old-key"},
                clients={"persistent":[{"name":"TV","ids":["10.20.1.14"]}]},
                querylog={"file_enabled":True,"dir_path":"/tmp/old","interval":"168h"},
                statistics={"interval":"720h"},
                filtering={"rewrites":[{"domain":"x.test","answer":"192.0.2.3"}]},
                filters=[dict(id=313,enabled=True,url="https://example.test/a.txt",name="A"),
                         dict(id=14,enabled=False,url="https://example.test/b.txt",name="B")],
                user_rules=["||ad.example^"])


class Profile(unittest.TestCase):
    def load(self, obj):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d)/"config.yaml"
            src.write_text(json.dumps(obj))
            return load_profile(src)

    def test_selective_import(self):
        obj = self.load(example())
        self.assertEqual(enabled_ids(obj),[313])
        base = ucg.config("new",ucg.lan("10.20.1.1/24"),ports=(1060,13002,13450))
        try:
            raw = merge(base,obj)
        except ValueError as err:
            if "PyYAML or Ruby" in str(err):
                self.skipTest("Optional YAML reader unavailable")
            raise
        cfg = json.loads(raw)
        self.assertEqual(cfg["dns"]["port"],1060)
        self.assertEqual(cfg["dns"]["bind_hosts"],["127.0.0.1","10.20.1.1"])
        self.assertEqual(cfg["dns"]["cache_size"],4194304)
        self.assertEqual(cfg["dns"]["ratelimit_subnet_len_ipv4"],32)
        self.assertFalse(cfg["querylog"]["file_enabled"])
        self.assertEqual(cfg["statistics"]["interval"],"24h")
        self.assertEqual(cfg["http"]["address"],"127.0.0.1:13002")
        self.assertFalse(cfg["dhcp"]["enabled"])
        self.assertNotIn("10.20.1.1",cfg["dns"]["upstream_dns"])
        for secret in (b"old-admin",b"old-key",b"/tmp/old",b"do-not-copy"):
            self.assertNotIn(secret,raw)
        self.assertNotIn("clients",cfg)
        self.assertEqual(set(obj),{"filters","whitelist_filters","filtering","user_rules"})
        self.assertNotIn(b"10.20.1.14",raw)
        self.assertEqual(cfg["filtering"]["rewrites"],obj["filtering"]["rewrites"])
        self.assertEqual(cfg["user_rules"],["||ad.example^","||dns-healthcheck.test^"])

    def test_reject_incompatible_profile(self):
        for key, value in [("schema_version",34),("filters",None),("filtering","bad"),
                           ("filtering",{"rewrites":[{"domain":"x.test"}]}),
                           ("filtering",{"rewrites":[{"domain":"dns-healthcheck.test","answer":"192.0.2.9"}]}),
                           ("filtering",{"rewrites_enabled":"yes"}),
                           ("filtering",{"rewrites":[{"domain":"a","answer":"b","enabled":1}]}),
                           ("user_rules",["@@||dns-healthcheck.test^"])]:
            obj=example()
            obj[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.load(obj)

    def test_no_settings_outside_filter_selection(self):
        old=example()
        old['dns'].update(ratelimit=6,ratelimit_subnet_len_ipv4=18,enable_dnssec=True)
        old['clients']['persistent'][0]['upstreams']=['192.0.2.80']
        old['filtering'].update(blocking_mode='nxdomain',protection_enabled=False,rewrites_enabled=False)
        old['filtering']['rewrites'][0].update(enabled=False,local_private_note='discard')
        old['whitelist_filters']=[dict(id=700,enabled=False,name='allow',url='https://example.test/ok',note='discard')]
        simple=self.load(old)
        self.assertEqual(set(simple),{'filtering','filters','user_rules','whitelist_filters'})
        self.assertNotIn('discard',json.dumps(simple))
        self.assertEqual(set(simple['filtering']),{'rewrites','rewrites_enabled'})
        base=dict(users=[dict(name='new')],dns=dict(ratelimit=0,ratelimit_subnet_len_ipv4=32),
                  filtering=dict(blocking_mode='default',protection_enabled=True),user_rules=['||dns-healthcheck.test^'])
        for source in (old,simple):
            result=json.loads(merge(json.dumps(base),source))
            self.assertEqual(result['users'],base['users'])
            self.assertEqual(result['dns'],base['dns'])
            self.assertNotIn('clients',result)
            self.assertNotIn('querylog',result)
            self.assertFalse(result['filtering']['rewrites_enabled'])
            self.assertFalse(result['filtering']['rewrites'][0]['enabled'])
            self.assertEqual(result['filtering']['blocking_mode'],'default')
            self.assertTrue(result['filtering']['protection_enabled'])
            self.assertEqual(result['whitelist_filters'][0]['id'],700)

    def test_duplicate_or_local_filters(self):
        for url in ("file:///tmp/foo","https://user:pw@example.org/list","http://example.org/list","javascript:void(0)"):
            obj=example()
            obj["filters"][0]["url"]=url
            with self.assertRaises(ValueError):
                self.load(obj)
        obj=example()
        obj["whitelist_filters"]=obj["filters"]
        with self.assertRaises(ValueError):
            self.load(obj)

    def test_loop_avoidance_even_locally(self):
        facts = ucg.Facts('arm64',{"10.20.1.1/24":["br0"],"192.168.10.1/24":["br10"]},set(),False)
        with patch.object(ucg,"execute",return_value=facts),patch.object(ucg,"upload") as upload:
            for opts in (["--zone","local=192.168.10.1"],["--upstream","10.20.1.1"],
                         ["--upstream","https://192.168.10.1/dns-query"],["--zone","-test.foo=10.0.4.4"]):
                with self.assertRaises((ValueError,SystemExit)),patch("sys.stderr",io.StringIO()):
                    ucg.main(["--host","10.20.1.1","install",*opts])
            upload.assert_not_called()

    def test_dns_redirect_guard(self):
        with patch.object(ucg,"execute") as remote,self.assertRaises(ValueError):
            ucg.main(["dns-on","--lan","10.0.0.1/8","--from","10.0.0.0/8"])
        remote.assert_not_called()

    def test_many_subnets_and_hosts(self):
        for prefix in range(16,31):
            addr=ucg.lan(f"192.168.0.1/{prefix}")
            self.assertEqual(ucg.source("192.168.0.2",addr),"192.168.0.2/32")
            self.assertIn(str(addr.network).encode(),ucg.config("a",addr))
            with self.assertRaises(ValueError):
                ucg.source(addr.network.broadcast_address,addr)

    def test_shell_metacharacters(self):
        for text in ("abc;exit","hello world","a" * 64,"-abc","abc-","host\nid"):
            with patch.object(ucg,"execute") as remote,self.assertRaises(ValueError):
                ucg.main(["login","--hostname="+text])
            remote.assert_not_called()

    def test_purge_does_not_depend_on_incomplete_release(self):
        with patch.object(ucg.sp,"run") as run:
            ucg.main(["purge","--confirm","DELETE"])
        self.assertIn("bash -s -- purge",run.call_args.args[0][-1])
        self.assertIn(b"check_units",run.call_args.kwargs["input"])
