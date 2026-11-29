from pathlib import Path
import tempfile
import unittest
import zipfile

import release


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = self.root / 'base'
        self.base.mkdir()
        for path, data in {'bin.dll': b'old', 'resource': b'kept', 'seal': b'old seal'}.items():
            (self.base / path).write_bytes(data)
        self.stage = self.root / 'stage'
        self.stage.mkdir()
        release.stage_files(self.base, self.stage, ('bin.dll', 'resource', 'seal'), {'bin.dll', 'seal'})

    def test_only_unmodified_files_share_inode(self):
        self.assertTrue((self.stage / 'resource').samefile(self.base / 'resource'))
        for name in ('bin.dll', 'seal'):
            self.assertFalse((self.stage / name).samefile(self.base / name))
            (self.stage / name).write_bytes(b'changed')
        self.assertEqual((self.base / 'bin.dll').read_bytes(), b'old')
        self.assertEqual((self.base / 'seal').read_bytes(), b'old seal')

    def test_archive_checks_exact_names_and_content(self):
        archive = self.root / 'archive.zip'
        files = {p.name: {'bytes': p.stat().st_size, 'sha256': release.sha(p)} for p in self.stage.iterdir()}
        release.make_zip(self.stage, archive, files)
        self.assertEqual(release.verify_zip(archive, files)['files'], 3)
        tampered = self.root / 'tampered.zip'
        with zipfile.ZipFile(tampered, 'x') as handle:
            for name in files:
                data = b'bad' if name == 'bin.dll' else (self.stage / name).read_bytes()
                handle.writestr(f'{release.PREFIX}/{name}', data)
        with self.assertRaisesRegex(ValueError, 'hash'):
            release.verify_zip(tampered, files)
        with zipfile.ZipFile(tampered, 'a') as handle:
            handle.writestr(f'{release.PREFIX}/RESOURCE', b'kept')
        with self.assertRaisesRegex(ValueError, 'inventory'):
            release.verify_zip(tampered, files)

    def test_only_allowlisted_r5_updates(self):
        old = {name: {'sha256': release.sha(self.base / name)} for name in ('bin.dll', 'resource', 'seal')}
        new = {**old, 'bin.dll': {'sha256': '1' * 64}, 'extra': {'sha256': '2' * 64}}
        receipt = release.preservation(old, new, {'bin.dll'}, {'extra'})
        self.assertEqual(receipt['protected'], {'resource': old['resource']['sha256'], 'seal': old['seal']['sha256']})
        self.assertEqual(receipt['changed']['bin.dll']['before'], old['bin.dll']['sha256'])
        new['resource'] = {'sha256': '3' * 64}
        with self.assertRaisesRegex(ValueError, 'resource'):
            release.preservation(old, new, {'bin.dll'}, {'extra'})


if __name__ == '__main__':
    unittest.main()
