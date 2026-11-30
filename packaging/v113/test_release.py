#!/usr/bin/env python3
"""Real archive and immutable-payload guard tests, without building a product."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('v113_release_tests', HERE / 'release.py')
release = importlib.util.module_from_spec(spec); spec.loader.exec_module(release)


class DeliveryGuards(unittest.TestCase):
    def test_model_and_historical_probe_changes_fail_preservation(self):
        old = {'model.bin': {'bytes': 1, 'sha256': 'a'},
               'opennr/dlssnr-amd/nr_present_probe.exe': {'bytes': 1, 'sha256': 'b'}}
        for target in old:
            new = {**old, **{name: {'bytes': 1, 'sha256': 'c'} for name in release.ADDED}}
            new[target] = {'bytes': 1, 'sha256': 'changed'}
            with self.subTest(target=target):
                with self.assertRaisesRegex(RuntimeError, 'Protected'):
                    release.preservation(old, new)

    def test_no_baseline_file_may_disappear(self):
        with self.assertRaisesRegex(RuntimeError, 'removed'):
            release.preservation({'old.txt': {}}, {})

    def test_zip_reads_back_real_bytes_and_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); path = root / 'run.sh'; path.write_bytes(b'#!/bin/sh\nexit 0\n'); path.chmod(0o755)
            result = release.zip_write(root / 'delivery.zip', {'source/run.sh': path, 'source/identity.txt': b'abc\n'})
            self.assertTrue(result['all_members_read_back'])
            self.assertEqual(result['files'], 2)
            with zipfile.ZipFile(root / 'delivery.zip') as archive:
                self.assertEqual(archive.read('source/run.sh'), b'#!/bin/sh\nexit 0\n')
                self.assertEqual(archive.getinfo('source/run.sh').external_attr >> 16, 0o100755)

    def test_case_colliding_zip_paths_fail_before_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'bad.zip'
            with self.assertRaisesRegex(RuntimeError, 'collision'):
                release.zip_write(path, {'Root/File.txt': b'a', 'root/file.txt': b'b'})
            self.assertFalse(path.exists())


if __name__ == '__main__':
    unittest.main()
