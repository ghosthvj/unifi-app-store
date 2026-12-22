"""Comprueba el catálogo y el comando de inicio sin red ni acceso al router."""
import re
import subprocess
import unittest

import verificar as ci
from compat import APPLICATIONS


class GuiaPublica(unittest.TestCase):
    def test_catalogo_del_readme(self):
        intro = (ci.ROOT / 'README.md').read_text(encoding='utf-8').split('## Cómo empezar')[0]
        count = re.search(r'\b(\d+) apps? disponibles?\b', intro)
        self.assertIsNotNone(count, 'Indica cuántas apps hay disponibles en el README')
        self.assertEqual(int(count[1]), len(APPLICATIONS))
        rows = [line.split('|') for line in intro.splitlines() if line.startswith('|')][2:]
        self.assertEqual(len(rows), len(APPLICATIONS), 'Actualiza la tabla del catálogo')
        for row, app in zip(rows, APPLICATIONS):
            self.assertIn(app.name, row[1])
            self.assertEqual(row[2].strip(), app.category)

    def test_comando_del_primer_bloque(self):
        version = ci.pack.version(ci.pack.collect(ci.ROOT)[1])
        url = f'https://raw.githubusercontent.com/jcastro/unifi-app-store/v{version}/install.sh'
        expected = ("( instalador=$(curl -q -fsSL --proto '=https' --proto-redir '=https' "
                    f'--max-time 60 {url}) && bash -c "$instalador" )')
        for guide in ('README.md', 'docs/instalacion.md'):
            text = (ci.ROOT / guide).read_text(encoding='utf-8')
            first = re.search(r'^```[^\n]*\n(.*?)\n```$', text, re.M | re.S)
            self.assertIsNotNone(first, guide)
            self.assertEqual(first[1], expected, guide)

        # A partial response can contain valid shell code. Only run it on success.
        stub = """curl() { echo 'echo asistente'; return "$result"; }
"""
        for shell in ('sh', 'bash'):
            for code in (0, 18, 22):
                with self.subTest(shell=shell, curl=code):
                    proc = subprocess.run([shell, '-c', f'result={code}\n' + stub + expected],
                                          text=True, capture_output=True, timeout=5)
                    self.assertEqual(proc.returncode, code, proc.stderr)
                    self.assertEqual(proc.stdout, '' if code else 'asistente\n')
