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
import wizard as wizard
import router
import ucg


class GuidedCLI(unittest.TestCase):
    def demo(self, answers, *, complete=True):
        result = sp.run(['sh', 'setup.sh', '--demo-wizard', '3'],
                        input='\n'.join(answers)+'\n', cwd=ucg.ROOT,
                        env=dict(os.environ, NO_COLOR='1', TERM='dumb'), text=True,
                        timeout=15, capture_output=True)
        self.assertNotIn('Traceback', result.stderr)
        self.assertNotIn('Password ·', result.stdout)
        self.assertNotIn('login.tailscale.com/', result.stdout)
        if complete:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('No changes were made', result.stdout)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('interrupted', result.stderr)
        return result.stdout

    def test_only_one_app_and_one_basic_question(self):
        titles = ['AdGuard Home', 'Tailscale', 'Local summary']
        for index,title in enumerate(titles,1):
            with self.subTest(app=title):
                text=self.demo([str(index),'','INSTALL'])
                before,summary=text.split('Review your selection')
                self.assertIn('Choose one app', before)
                self.assertEqual(before.count('Choose ['),1)
                self.assertEqual(before.count('App setup'),1)
                self.assertEqual(summary.count('Type INSTALL to continue'),1)
                self.assertIn('On the gateway, downloads',summary)
                for other in titles:
                    self.assertEqual(other in summary,other==title)
                self.assertIn(['Dashboard access · 10.73.0.2','No incoming connections','Every 5 minutes'][index-1],summary)
                for extra in ('Allow incoming','Share any','Network numbers','E1, E2'):
                    self.assertNotIn(extra,before)

    def test_multiple_choices_never_enter_setup(self):
        for size in (2,3):
            for ids in itertools.permutations(('1','2','3'),size):
                with self.subTest(ids=ids):
                    text=self.demo([','.join(ids),'q'])
                    self.assertIn('Choose one app by number or name.',text)
                    self.assertNotIn('App setup',text)
                    self.assertNotIn('Type INSTALL',text)

    def test_blank_or_wrong_confirmation_does_not_apply(self):
        for word in ('', 'yes', 'install', 'NO'):
            with self.subTest(word=word):
                text = self.demo(['1','',word])
                self.assertNotIn('On the gateway, downloads',text)
                self.assertNotIn('approve a private link',text)

    def test_closed_input_at_each_question(self):
        for n in range(1,4):
            with self.subTest(n=n):
                text = self.demo(['1,2','1',''][:n],complete=False)
                self.assertNotIn('On the gateway, downloads',text)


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
                    self.assertEqual(sum('Local IP of the computer' in c.args[0]
                                         for c in prompt.call_args_list),int(needs_ip))
                    self.assertEqual(view.getvalue().count('App '),len(selected))
                    self.assertIn('Canceled before installation',view.getvalue())
                    self.assertEqual(start.call_count,1)
                    self.assertEqual(start.call_args.args[1],'doctor')
                    self.assertEqual([c.args[0][4] for c in command.call_args_list],['plan'])
                    download.assert_not_called()
                    write.assert_not_called()
