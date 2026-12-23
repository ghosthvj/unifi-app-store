"""Check the catalog and quick start command offline."""
import re
import subprocess
import unittest

import verify as ci
from compat import APPLICATIONS


class PublicGuide(unittest.TestCase):
    def test_readme_catalog(self):
        intro = (ci.ROOT / 'README.md').read_text(encoding='utf-8').split('## Catalog', 1)[1]
        count = re.search(r'\b(\d+) apps? available\b', intro)
        self.assertIsNotNone(count, 'Include the available app count in the README')
        self.assertEqual(int(count[1]), len(APPLICATIONS))
        rows = [line.split('|') for line in intro.splitlines() if line.startswith('|')][2:]
        self.assertEqual(len(rows), len(APPLICATIONS), 'Update the app table')
        for row, app in zip(rows, APPLICATIONS):
            self.assertIn(app.name, row[1])
            self.assertEqual(row[2].strip(), app.category)

    def test_readme_stays_single_app(self):
        text = (ci.ROOT / 'README.md').read_text(encoding='utf-8')
        self.assertIn('one app at a time',text.lower())
        self.assertIn('/data/ucg-fiber/current/open',text)
        self.assertLess(text.index('## Quick start'),text.index('## Catalog'))
        self.assertNotIn('1,2',text)

    def test_shortcut_and_fallback(self):
        for guide in ('README.md','docs/maintenance.md','docs/recovery.md'):
            with self.subTest(guide=guide):
                text=(ci.ROOT/guide).read_text(encoding='utf-8')
                self.assertLess(text.index('unifistore'),text.index('/data/ucg-fiber/current/open'))

    def test_gateway_feedback_links(self):
        template = 'gateway-test.yml'
        self.assertTrue((ci.ROOT / '.github' / 'ISSUE_TEMPLATE' / template).is_file())
        link = f'({ci.notes.REPO}/issues/new?template={template})'
        for guide in ('README.md', 'TESTING.md', 'docs/README.md'):
            with self.subTest(guide=guide):
                self.assertIn(link, (ci.ROOT / guide).read_text(encoding='utf-8'))

    def test_first_command(self):
        version = ci.pack.version(ci.pack.collect(ci.ROOT)[1])
        url = f'https://raw.githubusercontent.com/jcastro/unifi-app-store/v{version}/install.sh'
        expected = ("( installer=$(curl -q -fsSL --proto '=https' --proto-redir '=https' "
                    f'--max-time 60 {url}) && bash -c "$installer" )')
        for guide in ('README.md', 'docs/installation.md'):
            text = (ci.ROOT / guide).read_text(encoding='utf-8')
            first = re.search(r'^```[^\n]*\n(.*?)\n```$', text, re.M | re.S)
            self.assertIsNotNone(first, guide)
            self.assertEqual(first[1], expected, guide)

        # A partial response can contain valid shell code. Only run it on success.
        stub = """curl() { echo 'echo wizard'; return "$result"; }
"""
        for shell in ('sh', 'bash'):
            for code in (0, 18, 22):
                with self.subTest(shell=shell, curl=code):
                    proc = subprocess.run([shell, '-c', f'result={code}\n' + stub + expected],
                                          text=True, capture_output=True, timeout=5)
                    self.assertEqual(proc.returncode, code, proc.stderr)
                    self.assertEqual(proc.stdout, '' if code else 'wizard\n')
