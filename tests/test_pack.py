"""The package should only include explicitly listed files, even when local data exists."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import build_package as pack


class Archive(unittest.TestCase):
    def test_inventory(self):
        name,files=pack.collect(pack.ROOT)
        self.assertRegex(name,r'^UniFi-App-Store-\d+\.\d+\.\d+$')
        self.assertFalse(any(f.startswith(('.cache/','data/','dist/','.git/')) for f in files))
        self.assertIn('SHA256SUMS',files)
        self.assertNotIn('SHA256SUMS',files['SHA256SUMS'].decode())
        self.assertEqual(len(files['SHA256SUMS'].splitlines()),len(files)-1)
        for key,body in files.items():
            if key!='SHA256SUMS':
                self.assertIn((pack.digest(body)+'  '+key+'\n').encode(),files['SHA256SUMS'])

    def test_version_drift(self):
        _,files=pack.collect(pack.ROOT)
        for file in ('ucg.py','install.sh','command.py','README.md','DISTRIBUTION.md'):
            with self.subTest(file=file),self.assertRaises(ValueError):
                pack.version(dict(files,**{file:b'other'}))

    def test_symlinks_and_local_files(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d).resolve()
            (base/'private').write_bytes(b'local')
            (base/'README.md').symlink_to('private')
            for name in ('private','README.md','../escape'):
                with self.assertRaises(ValueError):
                    pack.read_source(base,name)

    def test_executable_digest(self):
        reader=pack.read_source
        def damaged(root,name):
            return b'changed' if name=='helper/ucg-arm' else reader(root,name)
        with patch.object(pack,'read_source',side_effect=damaged),self.assertRaisesRegex(ValueError,'Unknown helper checksum'):
            pack.collect(pack.ROOT)

    def test_duplicate_release_keeps_original(self):
        with tempfile.TemporaryDirectory() as d,patch('builtins.print'):
            base=Path(d).resolve()
            out=base/'dist'
            out.mkdir()
            src=base/'sample'
            src.write_bytes(b'first')
            pack.save([src],out)
            src.unlink()
            src.write_bytes(b'first')
            pack.save([src],out)
            src.write_bytes(b'second')
            with self.assertRaises(ValueError):
                pack.save([src],out)
            self.assertEqual((out/'sample').read_bytes(),b'first')
