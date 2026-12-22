"""Preserve local AdGuard preferences on upgrades."""
import json
from pathlib import Path
import tempfile
import unittest

from gateway import lan
import ucg

CONFIG="""dns:
  ratelimit: 0
querylog:
  ignored:
    - private.test
    - 'another.test'
  enabled: false
  ignored_enabled: true
statistics:
  ignored: []
  enabled: true
  ignored_enabled: false
user_rules:
  - '||dns-healthcheck.test^'
"""


class QuietProbe(unittest.TestCase):
    def test_upgrade_legacy_name(self):
        old=CONFIG.replace('dns-healthcheck.test','ucg-block.test').replace('private.test','ucg-block.test')
        new=lan.quiet_probe(old)
        self.assertNotIn('ucg-block.test',new)
        self.assertEqual(new.count('dns-healthcheck.test'),3)
        self.assertIn("'||dns-healthcheck.test^'",new)
        self.assertEqual(lan.quiet_probe(new),new)

    def test_seed(self):
        for trial in (False,True):
            raw=ucg.config('',trial=trial).decode()
            self.assertEqual(raw.count('  ignored: [dns-healthcheck.test]'),2)
            self.assertEqual(raw.count('  ignored_enabled: true'),2)
            self.assertIn("'||dns-healthcheck.test^'",raw)

    def test_upgrade(self):
        expected=CONFIG.replace('  ignored: []','  ignored:').replace('  ignored:\n','  ignored:\n    - dns-healthcheck.test\n')
        expected=expected.replace('ignored_enabled: false','ignored_enabled: true')
        self.assertEqual(lan.quiet_probe(CONFIG),expected)
        self.assertEqual(lan.quiet_probe(expected),expected)

    def test_missing_fields(self):
        raw='querylog:\n  enabled: false\nstatistics:\n  enabled: false\n'
        result=lan.quiet_probe(raw)
        self.assertEqual(result.count('ignored_enabled: true'),2)
        self.assertEqual(result.count('  enabled: false'),2)

    def test_json(self):
        raw=json.dumps(dict(querylog=dict(ignored=['keep.test']),statistics=dict(enabled=False)))
        cfg=json.loads(lan.quiet_probe(raw))
        self.assertEqual(cfg['querylog']['ignored'],['keep.test','dns-healthcheck.test'])
        self.assertEqual(cfg['statistics'],dict(enabled=False,ignored_enabled=True,ignored=['dns-healthcheck.test']))
        self.assertEqual(json.loads(lan.quiet_probe(json.dumps(cfg))),cfg)

    def test_safe_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'config'
            path.write_text(CONFIG)
            lan.migrate_probe(path)
            self.assertEqual(path.stat().st_mode&0o777,0o600)
            ino=path.stat().st_ino
            lan.migrate_probe(path)
            self.assertEqual(path.stat().st_ino,ino)
            link=Path(tmp)/'link'
            link.symlink_to(path)
            with self.assertRaises(ValueError):lan.migrate_probe(link)
            for raw in ('invalid',CONFIG.replace('ignored: []','ignored: [other.test]'),
                        CONFIG.replace('statistics:','statistics:\n  ignored: []')):
                path.write_text(raw)
                with self.assertRaises(ValueError):lan.migrate_probe(path)
                self.assertEqual(path.read_text(),raw)
