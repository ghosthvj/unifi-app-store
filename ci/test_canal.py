"""Regresiones del canal, sin red ni credenciales."""
import unittest
from unittest.mock import patch
import canal


def version(tag, test=False, draft=False):
    return {'tag_name':tag,'prerelease':test,'draft':draft}


class Channel(unittest.TestCase):
    def test_wait(self):
        for rows in [[],[version('v1.4.11',True)],[version('v1.4.0',draft=True)],[version('v1.4.2-rc')]]:
            self.assertIsNone(canal.select(rows))

    def test_numeric(self):
        rows = [version('v1.4.12',True),version('v1.4.10'),version('v1.4.9'),version('v2.0.0',draft=True)]
        self.assertEqual(canal.select(rows),rows[1])
        self.assertEqual(canal.select(rows,'v1.4.12'),rows[0])
        for bad in ['v2.0.0','v1.4.13','v1.04.12','main','latest','v1.0.0/otro']:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                canal.select(rows,bad)

    def test_not_eligible(self):
        with patch.object(canal,'rest',side_effect=[{'sha':'a'*40},{'workflow_runs':[]}]):
            with self.assertRaises(ValueError):
                canal.eligible(version('v1.4.11'))

    def test_private_cannot_be_promoted(self):
        with self.assertRaises(ValueError):
            canal.deliver(version('v1.4.11',True),'')

    def test_excluded_files(self):
        self.assertFalse(any(f.startswith(('tests/','tools/','comando.py','.github/','ci/','canal/','docs/','helper/main.go'))
                             for f in canal.FILES))
