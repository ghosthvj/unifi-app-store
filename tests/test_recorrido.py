"""Exercise the actual entry point and the gateway's prompts without making changes."""
import contextlib
import io
import itertools
import os
from pathlib import Path
import re
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch

import compat
import instalar as wizard
import router
import ucg


class GuidedCLI(unittest.TestCase):
    def demo(self, answers, *, complete=True):
        result = sp.run(['sh', 'instalar.sh', '--demo-asistente', '3'],
                        input='\n'.join(answers)+'\n', cwd=ucg.ROOT,
                        env=dict(os.environ, NO_COLOR='1', TERM='dumb'), text=True,
                        timeout=15, capture_output=True)
        self.assertNotIn('Traceback', result.stderr)
        self.assertNotIn('Contraseña ·', result.stdout)
        self.assertNotIn('login.tailscale.com/', result.stdout)
        if complete:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('No se han hecho cambios', result.stdout)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('interrumpida', result.stderr)
        return result.stdout

    def test_all_seven_paths_one_basic_prompt_per_app(self):
        titles = ['AdGuard Home', 'Tailscale', 'Resumen local']
        for count in (1, 2, 3):
            for ids in itertools.combinations(range(1,4), count):
                with self.subTest(ids=ids):
                    keys = ','.join(str(i) for i in reversed(ids))
                    text = self.demo([keys, '', *['']*count, 'INSTALAR'])
                    before, summary = text.split('Revisa tu selección')
                    headings = re.findall(r'^\s*([^\n]+?) +Aplicación (\d+) de (\d+)$',before,re.M)
                    self.assertEqual(headings, [(titles[i-1],str(position),str(count))
                                                for position,i in enumerate(ids,1)])
                    self.assertEqual(before.count('Elige ['),count)
                    self.assertEqual(summary.count('Escribe INSTALAR para continuar'),1)
                    self.assertIn('En el router empezarían',summary)
                    for i,title in enumerate(titles,1):
                        self.assertEqual(title in summary,i in ids)
                    if 1 in ids:
                        self.assertIn('Acceso al panel · 10.73.0.2',summary)
                        self.assertIn('Filtrar DNS · 10.73.0.2',summary)
                    if 2 in ids:self.assertIn('Sin conexiones entrantes',summary)
                    if 3 in ids:self.assertIn('Cada 5 minutos',summary)
                    for extra in ('¿Permitir conexiones','¿Compartir alguna','Números de red','E1, E2'):
                        self.assertNotIn(extra,before)

    def test_blank_or_wrong_confirmation_does_not_apply(self):
        for word in ('', 'sí', 'instalar', 'NO'):
            with self.subTest(word=word):
                text = self.demo(['1,2,3','','','','',word])
                self.assertNotIn('En el router empezarían',text)
                self.assertNotIn('aprobar un enlace privado',text)

    def test_closed_input_at_each_question(self):
        for n in range(1,6):
            with self.subTest(n=n):
                text = self.demo(['1,2,3']+['']*(n-1),complete=False)
                self.assertNotIn('En el router empezarían',text)


class MinimalGateway(unittest.TestCase):
    def test_debug_only_needs_address_if_not_already_known(self):
        for apps in ('adguard','tailscale','both'):
            for known in (True,False):
                with self.subTest(apps=apps,known=known),tempfile.TemporaryDirectory() as tmp:
                    selected = compat.REGISTRY.members(apps)
                    facts = ucg.Facts('arm64', {'10.73.0.1/24':['br0']}, set(), False,
                                      apps=apps,peer='10.73.0.2' if known else '',
                                      zones={'br0':'UBIOS_LAN_LOCAL_USER'})
                    needs_ip = 'adguard' in selected and not known
                    answers = (['10.73.0.2'] if needs_ip else []) + ['']*len(selected) + ['']
                    with contextlib.redirect_stdout(io.StringIO()) as view, \
                         patch.object(router,'D',Path(tmp)/'empty'),patch.object(wizard,'catalog',return_value=apps), \
                         patch('builtins.input',side_effect=answers) as prompt, \
                         patch.object(ucg,'execute',return_value=facts) as start, \
                         patch.object(ucg,'main',return_value=facts) as command, \
                         patch.object(ucg,'fetch') as download,patch.object(ucg,'upload') as write:
                        router.wizard()
                    self.assertEqual(len(prompt.call_args_list),len(answers))
                    self.assertEqual(sum('IP local del ordenador' in c.args[0]
                                         for c in prompt.call_args_list),int(needs_ip))
                    self.assertEqual(view.getvalue().count('Aplicación '),len(selected))
                    self.assertIn('Cancelado antes de instalar',view.getvalue())
                    self.assertEqual(start.call_count,1)
                    self.assertEqual(start.call_args.args[1],'doctor')
                    self.assertEqual([c.args[0][4] for c in command.call_args_list],['plan'])
                    download.assert_not_called()
                    write.assert_not_called()
