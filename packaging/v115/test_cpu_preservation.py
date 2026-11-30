#!/usr/bin/env python3
"""CPU cleanup must retain real result/log bytes and bind their release copies."""
from __future__ import annotations
import gzip
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location('v115_preserve_' + name, HERE / (name + '.py'))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


class CpuPreservationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='cpu-preserve-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.runner, self.evidence = load('run_cpu'), load('evidence')

    def group(self):
        group = self.root / 'runner-temp/group-01'
        (group / 'runner').mkdir(parents=True); (group / 'tmp').mkdir()
        return group

    def test_cleanup_preserves_results_json_and_inner_logs_before_removing_objects(self):
        group = self.group()
        wanted = {'runner/results.json': b'{"fixture_only":true,"result":"retained"}\n',
                  'runner/nested/test.log': b'actual inner stdout\n',
                  'runner/nested.log': b'sibling workflow tee log\n',
                  'tmp/test.out': b'actual inner comparison output\n',
                  'runner/runtime/trace.csv': b'TimeInSeconds,MsBetweenPresents\n1.0,16.7\n'}
        for name, data in wanted.items():
            path = group / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
        (group / 'runner/large.obj').write_bytes(b'compiler intermediate')
        ref = self.runner.cleanup_group(group, group.parent)
        remaining = [path.read_bytes() for path in self.root.rglob('*') if path.is_file()]
        for name, data in wanted.items():
            with self.subTest(artifact=name): self.assertIn(data, remaining, 'Required result/log bytes were deleted: ' + name)
        self.assertFalse(group.exists())
        self.assertNotIn(b'compiler intermediate', remaining)
        files = self.evidence.validate_cpu_retained(self.root, {'index': 1, 'retained_evidence': ref})
        self.assertEqual(len(files), 6)  # Five retained payloads plus their hash manifest.

    def test_large_log_is_losslessly_compressed_and_revalidated_after_copy(self):
        group = self.group(); data = b'large raw evidence line\n' * 12000
        (group / 'runner/full.log').write_bytes(data)
        ref = self.runner.cleanup_group(group, group.parent)
        files = self.evidence.validate_cpu_retained(self.root, {'index': 1, 'retained_evidence': ref})
        payload = next(path for name, path in files.items() if name.endswith('.log.gz'))
        self.assertEqual(gzip.decompress(payload.read_bytes()), data)
        self.assertEqual(ref['storage_scope'], 'release-only')
        copied = self.root / 'assembled/cpu'
        for name, source in files.items():
            target = copied / name; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, target)
        shutil.rmtree(self.root / 'group-evidence')
        validated = self.evidence.validate_cpu_retained(copied, {'index': 1, 'retained_evidence': ref})
        self.assertEqual(set(files), set(validated))
        copied_payload = next(path for name, path in validated.items() if name.endswith('.log.gz'))
        copied_payload.write_bytes(copied_payload.read_bytes()[:-1] + b'!')
        with self.assertRaises(RuntimeError):
            self.evidence.validate_cpu_retained(copied, {'index': 1, 'retained_evidence': ref})

    def test_cpu_gate_requires_retention_manifest_and_returns_all_assembly_inputs(self):
        fixtures = load('test_evidence')
        guard = fixtures.EvidenceBoundaryTests('runTest'); guard.setUp(); self.addCleanup(guard.doCleanups)
        original, report, snapshot = guard.cpu_relocation_fixture()
        _, files = self.evidence.validate_cpu(original / 'results.json', snapshot, report['source_tree'])
        self.assertIn('group-evidence/group-01/manifest.json', files)
        self.assertTrue(any(name.endswith('/retained-fixture.json') for name in files))
        copied = self.root / 'assembly/cpu'
        for name, source in files.items():
            target = copied / name; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(source, target)
        shutil.rmtree(original)
        self.evidence.validate_cpu(copied / 'results.json', snapshot, report['source_tree'])
        broken = dict(report); broken['steps'] = [dict(row) for row in report['steps']]
        broken['steps'][0].pop('retained_evidence')
        (copied / 'results.json').write_text(json.dumps(broken))
        with self.assertRaises(RuntimeError):
            self.evidence.validate_cpu(copied / 'results.json', snapshot, report['source_tree'])

    def test_existing_destination_fails_before_original_evidence_is_deleted(self):
        group = self.group(); data = b'{"fixture_only":true}\n'; (group / 'runner/results.json').write_bytes(data)
        destination = self.root / 'group-evidence/group-01'; destination.mkdir(parents=True)
        (destination / 'previous.log').write_bytes(b'previous immutable evidence')
        with self.assertRaises(RuntimeError): self.runner.cleanup_group(group, group.parent)
        self.assertEqual((group / 'runner/results.json').read_bytes(), data)
        self.assertEqual((destination / 'previous.log').read_bytes(), b'previous immutable evidence')


if __name__ == '__main__':
    unittest.main()
