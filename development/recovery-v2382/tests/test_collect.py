import io
import json
from pathlib import Path
import struct
import sys
import tarfile
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common
import collect


def pe(architecture):
    data = bytearray(256)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 60, 128)
    data[128:132] = b'PE\0\0'
    struct.pack_into('<H', data, 132, 0x8664 if architecture == 'x64' else 0x14c)
    return bytes(data)


class CollectionTests(unittest.TestCase):
    def spec(self):
        return {'schema': 1, 'product_version': '2.3.8.2', 'product': {'revision': '2' * 40},
                'expected_cpu_groups': 43}

    def members(self, root):
        with tarfile.open(root / 'delivery/build-output.tar.gz') as archive:
            return {item.name: archive.extractfile(item).read() for item in archive if item.isfile()}

    def test_early_failure_remains_downloadable_without_accepting_a_build(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'did-not-start'
            summary = collect.collect(root, self.spec())
            self.assertFalse(summary['build_passed'])
            self.assertFalse(summary['passed'])
            self.assertEqual(summary['native_binaries'], {})
            members = self.members(root)
            self.assertIn('summary.json', members)
            self.assertEqual(summary['archive']['sha256'], common.sha((root / 'delivery/build-output.tar.gz').read_bytes()))

    def test_failed_build_keeps_full_logs_but_excludes_unrelated_binaries_and_credentials(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            common.write_json(root / 'status.json', {'passed': False, 'error': 'core compiler failed'})
            (root / 'build/cpu').mkdir(parents=True)
            (root / 'build/cpu/01.log').write_text('first\nGITHUB_TOKEN=ghp_private\nhttps://a.test/b?sig=private\nlast\n')
            (root / 'build/cpu/unrelated.dll').write_bytes(b'MZ private fixture')
            (root / 'build/cpu/01.sh').write_text('python3 -m unittest\n')
            summary = collect.collect(root, self.spec())
            members = self.members(root)
            self.assertFalse(summary['passed'])
            log = members['evidence/build/cpu/01.log'].decode()
            self.assertTrue(log.startswith('first\n'))
            self.assertTrue(log.endswith('last\n'))
            self.assertNotIn('ghp_private', log)
            self.assertNotIn('sig=private', log)
            self.assertNotIn('evidence/build/cpu/unrelated.dll', members)
            self.assertIn('evidence/build/cpu/01.sh', members)

    def test_only_exact_receipt_bound_native_outputs_are_returned(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            common.write_json(root / 'status.json', {'passed': True})
            for role, (filename, architecture) in common.BINARIES.items():
                directory = root / 'build' / role
                directory.mkdir(parents=True)
                raw = pe(architecture)
                (directory / filename).write_bytes(raw)
                common.write_json(directory / 'build-result.json', {
                    'passed': True, 'source_revision': '2' * 40, 'source_matches_revision': True,
                    'source_unchanged': True, 'bytes': len(raw), 'sha256': common.sha(raw)})
            (root / 'build/core/other.dll').write_bytes(b'unowned binary')
            summary = collect.collect(root, self.spec())
            self.assertTrue(summary['passed'])
            self.assertEqual(len(summary['native_binaries']), 7)
            members = self.members(root)
            self.assertEqual(len([name for name in members if name.startswith('binaries/')]), 7)
            self.assertNotIn('binaries/core/other.dll', members)

    def test_tampered_binary_is_not_returned_as_usable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            common.write_json(root / 'status.json', {'passed': True})
            directory = root / 'build/core'
            directory.mkdir(parents=True)
            raw = pe('x64')
            (directory / 'OptiScaler.dll').write_bytes(raw + b'changed')
            common.write_json(directory / 'build-result.json', {
                'passed': True, 'source_revision': '2' * 40, 'source_matches_revision': True,
                'source_unchanged': True, 'bytes': len(raw), 'sha256': common.sha(raw)})
            summary = collect.collect(root, self.spec())
            self.assertFalse(summary['passed'])
            self.assertTrue(summary['collection_errors'])
            self.assertNotIn('core', summary['native_binaries'])
            self.assertNotIn('binaries/core/OptiScaler.dll', self.members(root))

    def test_source_manifest_bytes_and_domain_token_keys_are_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = root / 'build/nr'
            directory.mkdir(parents=True)
            raw = b'{"z": 1, "tests/test_anr_dispatch_token159.py": "abcdef", "capture_token": 17}\n'
            (directory / 'source-files.json').write_bytes(raw)
            collect.collect(root, self.spec())
            self.assertEqual(self.members(root)['evidence/build/nr/source-files.json'], raw)


if __name__ == '__main__':
    unittest.main()
