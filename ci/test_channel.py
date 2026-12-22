"""Release channel regression tests without network access or credentials."""
import unittest
from unittest.mock import patch
import channel


def version(tag, test=False, draft=False):
    return {'tag_name':tag,'prerelease':test,'draft':draft}


class Channel(unittest.TestCase):
    def test_only_inert_standby_scripts_are_accepted(self):
        expected = b"# UniFi App Store\nprintf '%s\\n' 'No stable release yet. Nothing was installed.' >&2\nfalse\n"
        with patch.object(channel,'call',return_value=expected):
            self.assertTrue(channel.public_command(None))
        with patch.object(channel,'call',return_value=expected+b'unexpected\n'):
            self.assertFalse(channel.public_command(None))
        with patch.object(channel,'call',return_value=b'{"stable":null}'):
            self.assertIsNone(channel.read_current())

    def test_wait(self):
        for rows in [[],[version('v1.4.11',True)],[version('v1.4.0',draft=True)],[version('v1.4.2-rc')]]:
            self.assertIsNone(channel.select(rows))

    def test_numeric(self):
        rows = [version('v1.4.12',True),version('v1.4.10'),version('v1.4.9'),version('v2.0.0',draft=True)]
        self.assertEqual(channel.select(rows),rows[1])
        self.assertEqual(channel.select(rows,'v1.4.12'),rows[0])
        for bad in ['v2.0.0','v1.4.13','v1.04.12','main','latest','v1.0.0/other']:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                channel.select(rows,bad)

    def test_not_eligible(self):
        with patch.object(channel,'rest',side_effect=[{'sha':'a'*40},{'workflow_runs':[]}]):
            with self.assertRaises(ValueError):
                channel.eligible(version('v1.4.11'))

    def test_private_cannot_be_promoted(self):
        with self.assertRaises(ValueError):
            channel.deliver(version('v1.4.11',True),'')

    def test_excluded_files(self):
        self.assertFalse(any(f.startswith(('tests/','tools/','command.py','.github/','ci/','channel/','docs/','helper/main.go'))
                             for f in channel.FILES))

    def test_only_release_content_counts(self):
        item = dict(id=45,name='x.zip',size=33,state='uploaded',digest='sha256:123',updated_at='2026',download_count=0)
        first = dict(version('v1.4.11'),id=4,body='Notes',target_commitish='main',assets=[item])
        again = dict(first,assets=[dict(item,download_count=1)])
        self.assertTrue(channel.same_release(first,again))
        for changed in [None,dict(first,body='Other notes'),dict(first,prerelease=True),
                        dict(first,assets=[dict(item,digest='other')]),dict(first,assets=[])]:
            self.assertFalse(channel.same_release(first,changed))

    def test_activation_only_after_trial_and_revalidation(self):
        import hashlib
        r = dict(version('v1.4.12'),id=4,body='Notes',target_commitish='main',assets=[])
        digest = hashlib.sha256(b'zip').hexdigest()
        prefix = '/stable/1.4.12/'+digest
        phases = []
        def endpoint(path,token='',method='GET',data=None,limit=None):
            if method=='PUT':
                self.assertEqual(data,b'zip')
                phases.append('upload')
                return b'OK'
            if method=='POST':
                self.assertEqual(path,prefix+'/activate')
                phases.append('activate')
                return b'OK'
            if path==prefix+'/app.zip':return b'zip'
            return channel.rendered(prefix,bool(token))
        def run(script,path,token=None):
            self.assertEqual(path,prefix)
            self.assertEqual(script,channel.rendered(prefix,bool(token)))
            phases.append('preview' if token else 'verify')
        for release in [dict(r,prerelease=True),r]:
            phases.clear()
            with patch('builtins.print'), patch.object(channel,'eligible'), patch.object(channel,'bundle',return_value=b'zip'), \
                    patch.object(channel,'oidc',return_value='internal'), patch.object(channel,'exercise',side_effect=run), \
                    patch.object(channel,'call',side_effect=endpoint), patch.object(channel,'unavailable'), \
                    patch.object(channel,'rest',return_value=[release]), patch.object(channel,'public_command',return_value=True), \
                    patch.object(channel,'read_current',side_effect=[{'version':'1.4.9'},{'version':'1.4.12','sha':digest}]):
                if release['prerelease']:
                    with self.assertRaises(ValueError):channel.deliver(r,'')
                    self.assertEqual(phases,['upload','preview'])
                else:
                    channel.deliver(r,'')
                    self.assertEqual(phases,['upload','preview','activate','verify'])
