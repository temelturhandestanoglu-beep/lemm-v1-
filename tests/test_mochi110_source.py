"""Verify the full official source identity; this is not a GPU test."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
PIN = 'a0b75c37f9cb78d59fee830301607f1a5f72c875'


class UpstreamSource(unittest.TestCase):
    def test_complete_official_snapshot_and_explicit_adaptations(self):
        manifest = ROOT / 'provenance/mochi110-upstream.json'
        self.assertTrue(manifest.is_file(), 'complete Mochi v0.1.0 provenance is missing')
        record = json.loads(manifest.read_text())
        self.assertEqual(record['commit'], PIN)
        self.assertEqual(record['tag'], 'v0.1.0')
        self.assertEqual(len(record['files']), 1991)
        adaptations = record.get('adaptations', {})
        self.assertTrue(set(adaptations) <= set(record['files']))
        vendor = ROOT / 'third_party/mochizuki'
        errors = []
        for name, official in record['files'].items():
            path = vendor / name
            if not path.is_file():
                errors.append(name + ': missing')
                continue
            data = path.read_bytes()
            actual = hashlib.sha256(data).hexdigest()
            expected = adaptations.get(name, {}).get('sha256', official['sha256'])
            if actual != expected:
                errors.append(name + ': source identity mismatch')
            if name in adaptations:
                self.assertTrue(adaptations[name].get('reason'), name + ': unrecorded adaptation')
                self.assertNotEqual(expected, official['sha256'], name + ': redundant adaptation obscures provenance')
            else:
                blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
                if blob != official['git_blob']:
                    errors.append(name + ': git blob identity mismatch')
        self.assertEqual(errors, [], '\n'.join(errors[:30]))

    def test_retained_extensions_keep_separate_baseline_identity(self):
        record = json.loads((ROOT / 'provenance/mochi110-upstream.json').read_text())
        self.assertEqual(record['baseline_commit'], '5366a762494729e3e8c5c15e19392a5218b1ee59')
        retained = record['retained_baseline_only_files']
        self.assertEqual(len(retained), 12)
        self.assertFalse(set(retained) & set(record['files']))
        changes = record.get('retained_adaptations', {})
        self.assertTrue(set(changes) <= set(retained))
        for name, baseline in retained.items():
            with self.subTest(file=name):
                path = ROOT / 'third_party/mochizuki' / name
                self.assertTrue(path.is_file())
                expected = changes.get(name, {}).get('sha256', baseline)
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)
                if name in changes:
                    self.assertTrue(changes[name].get('reason'))
                    self.assertNotEqual(expected, baseline)

    def test_new_integration_helpers_are_not_labeled_as_official_files(self):
        record = json.loads((ROOT / 'provenance/mochi110-upstream.json').read_text())
        helpers = record['integration_helpers']
        self.assertEqual(len(helpers), 7)
        self.assertIn("windows/src/pe/nr_embedded_ffx_scope.h", helpers)
        self.assertFalse(set(helpers) & (set(record['files']) | set(record['retained_baseline_only_files'])))
        for name, info in helpers.items():
            with self.subTest(file=name):
                self.assertTrue(info['reason'])
                path = ROOT / 'third_party/mochizuki' / name
                self.assertTrue(path.is_file())
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), info['sha256'])
        retired = record.get('retired_integration_helpers', {})
        self.assertEqual(set(retired), {'windows/src/core/nr_legacy_model.hpp'})
        self.assertFalse(set(retired) & (set(helpers) | set(record['files']) | set(record['retained_baseline_only_files'])))
        for name, info in retired.items():
            self.assertTrue(info['reason'])
            self.assertRegex(info['sha256'], r'^[a-f0-9]{64}$')
            self.assertFalse((ROOT / 'third_party/mochizuki' / name).exists())


if __name__ == '__main__':
    unittest.main()
