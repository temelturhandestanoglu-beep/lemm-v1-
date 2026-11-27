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
            else:
                blob = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
                if blob != official['git_blob']:
                    errors.append(name + ': git blob identity mismatch')
        self.assertEqual(errors, [], '\n'.join(errors[:30]))


if __name__ == '__main__':
    unittest.main()
