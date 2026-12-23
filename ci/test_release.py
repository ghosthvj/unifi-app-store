"""Small negative fixtures for the release checks. No token, network or real release."""
import json
from pathlib import Path
import stat
import tempfile
import unittest
import zipfile

import verify as ci


def entry(version):
    return f'## [{version}]({ci.notes.REPO}/releases/tag/v{version}) · 2026-12-22\n\nTest changes.\n'


class History(unittest.TestCase):
    def test_numeric_order(self):
        self.assertEqual(ci.history(entry('1.4.10')+entry('1.4.9'),'1.4.10','v1.4.10'),
                         'Test changes.')

    def test_missing_duplicate_unordered_empty_or_invalid(self):
        text = entry('1.4.11')
        for log in ('', text+text, text+entry('1.4.12'),entry('1.4.10'),text.replace('Test changes.',''),
                    text.replace('v1.4.11','v1.4.10'),text.replace('12-22','02-30')):
            with self.subTest(log=log), self.assertRaises(ValueError):
                ci.history(log,'1.4.11')

    def test_wrong_tag(self):
        for tag in ('latest','v1.4.10','1.4.11','v1.4.11-test'):
            with self.subTest(tag=tag),self.assertRaises(ValueError):
                ci.history(entry('1.4.11'),'1.4.11',tag)


class Published(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name)
        self.name='UniFi-App-Store-1.4.11'
        self.files={'ucg.py':b'VERSION = "1.4.11"\n','README.md':b'guide'}
        self.source=(self.name,'1.4.11',self.files,entry('1.4.11'))
        self.path=self.directory/(self.name+'.zip')
        self.write_zip(list(self.files.items()))
        self.body=ci.check_assets(self.directory,self.source)

    def write_zip(self, entries, mode=None):
        with zipfile.ZipFile(self.path,'w') as archive:
            for filename,data in entries:
                member=zipfile.ZipInfo(self.name+'/'+filename)
                permissions=0o755 if filename in ci.pack.EXECUTABLE else 0o644
                member.external_attr=(mode or (stat.S_IFREG | permissions)) << 16
                archive.writestr(member,data)
        check=ci.pack.digest(self.path.read_bytes())+'  '+self.path.name+'\n'
        self.path.with_suffix('.zip.sha256').write_text(check)

    def test_same_size_replacement_extra_path_and_missing_file(self):
        original=list(self.files.items())
        for entries in (original+[('../foreign',b'no')], original[:1],
                        [original[0],('README.md',b'other')], list(reversed(original))):
            self.write_zip(entries)
            with self.assertRaises(ValueError):ci.check_assets(self.directory,self.source)

    def test_links_and_wrong_mode(self):
        for mode in (stat.S_IFLNK|0o777,stat.S_IFREG|0o666):
            self.write_zip(list(self.files.items()),mode)
            with self.assertRaises(ValueError):ci.check_assets(self.directory,self.source)

    def test_bad_digest_or_notes(self):
        with self.assertRaisesRegex(ValueError,'notes'):
            ci.check_assets(self.directory,self.source,'Notes from a different release')
        self.path.with_suffix('.zip.sha256').write_text('0'*64+'  '+self.path.name)
        with self.assertRaisesRegex(ValueError,'SHA-256'):ci.check_assets(self.directory,self.source)

    def fixture(self):
        data=[self.path.read_bytes(),self.path.with_suffix('.zip.sha256').read_bytes()]
        meta={'tag_name':'v1.4.11','draft':False,'prerelease':False,'body':self.body,'assets':[
            {'id':i,'state':'uploaded','size':len(data[i]),'digest':'sha256:'+ci.pack.digest(data[i]),
             'name':self.name+ext} for i,ext in enumerate(('.zip','.zip.sha256'))]}
        def api(path,binary):
            if binary:
                self.assertIn(path,('/releases/assets/0','/releases/assets/1'))
                return data[int(path[-1])]
            self.assertEqual(path,'/releases/tags/v1.4.11')
            return json.dumps(meta).encode()
        return meta,api

    def test_checked_download(self):
        meta,api=self.fixture()
        with tempfile.TemporaryDirectory() as output:
            target=Path(output)
            text=ci.download('v1.4.11',self.name,target,api)
            self.assertEqual(ci.check_assets(target,self.source,text),meta['body'])

    def test_bad_metadata_or_attachment(self):
        for change in (lambda m:m.update(draft=True),lambda m:m.update(tag_name='v1.4.10'),
                       lambda m:m.update(prerelease=True),lambda m:m.pop('prerelease'),
                       lambda m:m.update(body=None),lambda m:m['assets'].pop(),
                       lambda m:m['assets'].append(m['assets'][1]),
                       lambda m:m['assets'][0].update(state='new'),
                       lambda m:m['assets'][0].update(size=ci.MAX_ARCHIVE+1),
                       lambda m:m['assets'][0].update(digest='sha256:'+'f'*64)):
            meta,api=self.fixture()
            change(meta)
            with tempfile.TemporaryDirectory() as output,self.assertRaises(ValueError):
                ci.download('v1.4.11',self.name,Path(output),api)
