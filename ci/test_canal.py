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

    def test_only_release_content_counts(self):
        item = dict(id=45,name='x.zip',size=33,state='uploaded',digest='sha256:123',updated_at='2026',download_count=0)
        first = dict(version('v1.4.11'),id=4,body='Notas',target_commitish='main',assets=[item])
        again = dict(first,assets=[dict(item,download_count=1)])
        self.assertTrue(canal.same_release(first,again))
        for changed in [None,dict(first,body='Otras notas'),dict(first,prerelease=True),
                        dict(first,assets=[dict(item,digest='otro')]),dict(first,assets=[])]:
            self.assertFalse(canal.same_release(first,changed))

    def test_activation_only_after_trial_and_revalidation(self):
        import hashlib
        r = dict(version('v1.4.12'),id=4,body='Notas',target_commitish='main',assets=[])
        digest = hashlib.sha256(b'zip').hexdigest()
        prefix = '/estable/1.4.12/'+digest
        phases = []
        def endpoint(path,token='',method='GET',data=None,limit=None):
            if method=='PUT':
                self.assertEqual(data,b'zip')
                phases.append('subir')
                return b'OK'
            if method=='POST':
                self.assertEqual(path,prefix+'/activar')
                phases.append('activar')
                return b'OK'
            if path==prefix+'/app.zip':return b'zip'
            return canal.rendered(prefix,bool(token))
        def run(script,path,token=None):
            self.assertEqual(path,prefix)
            self.assertEqual(script,canal.rendered(prefix,bool(token)))
            phases.append('ensayar' if token else 'verificar')
        for release in [dict(r,prerelease=True),r]:
            phases.clear()
            with patch('builtins.print'), patch.object(canal,'eligible'), patch.object(canal,'bundle',return_value=b'zip'), \
                    patch.object(canal,'oidc',return_value='interno'), patch.object(canal,'exercise',side_effect=run), \
                    patch.object(canal,'call',side_effect=endpoint), patch.object(canal,'unavailable'), \
                    patch.object(canal,'rest',return_value=[release]), patch.object(canal,'public_command',return_value=True), \
                    patch.object(canal,'read_current',side_effect=[{'version':'1.4.9'},{'version':'1.4.12','sha':digest}]):
                if release['prerelease']:
                    with self.assertRaises(ValueError):canal.deliver(r,'')
                    self.assertEqual(phases,['subir','ensayar'])
                else:
                    canal.deliver(r,'')
                    self.assertEqual(phases,['subir','ensayar','activar','verificar'])
