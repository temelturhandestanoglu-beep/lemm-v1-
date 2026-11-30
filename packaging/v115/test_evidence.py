#!/usr/bin/env python3
"""Boundary tests: release gates must reject incomplete or unrelated evidence."""
from __future__ import annotations

import importlib.util
import os
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
SOURCE = Path(os.environ.get('LEMMYLEVNI_TEST_SOURCE', HERE.parents[1]))


class EvidenceBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='v115-evidence-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        spec = importlib.util.spec_from_file_location('v115_evidence', Path(os.environ.get('LEMMYLEVNI_TEST_RUNNERS', HERE)) / 'evidence.py')
        self.evidence = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.evidence)

    def test_missing_cpu_groups_never_pass_with_true_summary(self):
        report = {'schema': 1, 'passed': True, 'source_revision': 'a' * 40, 'source_tree': 'b' * 40,
                  'source_unchanged': True, 'source_clean_before': True, 'source_clean_after': True,
                  'fixture': False, 'passed_groups': 53, 'failed_groups': 0, 'skipped_groups': 0,
                  'steps': []}
        path = self.root / 'cpu.json'; path.write_text(json.dumps(report))
        with self.assertRaisesRegex(RuntimeError, '53|snapshot|CPU'):
            self.evidence.validate_cpu(path, {'revision': 'a' * 40, 'files': {}}, 'b' * 40)

    def test_missing_terminal_item_cannot_be_reported_complete(self):
        config = self.evidence.integration_config()
        snapshot = {'revision': 'a' * 40, 'files': {
            'packaging/v115/integration.json': self.evidence.sha(HERE / 'integration.json')}}
        for item in config['accepted_items']:
            if item.get('acceptance_provenance'):
                provenance = item['acceptance_provenance']
                snapshot['files'][provenance['source_path']] = provenance['source_sha256']
        digest = self.evidence.snapshot_digest(snapshot)
        path = self.root / 'items.json'
        path.write_text(json.dumps({'schema': 1, 'passed': True, 'fixture': False,
            'source_revision': snapshot['revision'], 'source_tree': 'b' * 40,
            'source_unchanged': True, 'source_clean_before': True, 'source_clean_after': True,
            'source_manifest_sha256': digest, 'source_manifest_sha256_after': digest,
            'integration_sha256': snapshot['files']['packaging/v115/integration.json'],
            'execution_root': '/validator-fixture/items', 'source_root': '/validator-fixture/source',
            'python_executable': sys.executable, 'items': []}))
        with self.assertRaisesRegex(RuntimeError, 'item inventory'):
            self.evidence.validate_items(path, snapshot, 'b' * 40)

    def test_path_traversal_and_symlink_evidence_are_rejected(self):
        outside = self.root / 'outside.log'; outside.write_bytes(b'passed')
        inner = self.root / 'inner'; inner.mkdir()
        (inner / 'link.log').symlink_to(outside)
        for name in ('../outside.log', '/etc/passwd', 'link.log'):
            with self.subTest(name=name):
                with self.assertRaises(RuntimeError):
                    self.evidence.bound_file(inner, {'path': name, 'sha256': self.evidence.sha(outside)})

    def test_log_hash_is_verified_before_evidence_is_accepted(self):
        path = self.root / 'run.log'; path.write_bytes(b'failed')
        with self.assertRaisesRegex(RuntimeError, 'hash'):
            self.evidence.bound_file(self.root, {'path': 'run.log', 'sha256': '0' * 64})

    def cpu_relocation_fixture(self):
        # Real retained 1.1.4 CPU executions, copied as validator input only.
        # The fixture metadata establishes one isolated execution location;
        # every actual workflow script/log byte remains unchanged.
        original = self.root / 'execution/cpu';original.mkdir(parents=True)
        runner = self.evidence.load('v115_cpu_retention_fixture', HERE / 'run_cpu.py')
        baseline = Path('/workspace/library-files/lemmylevni-1.1.4-20261130/Lemmylevni-1.1.4-Tam.zip')
        with zipfile.ZipFile(baseline) as archive:
            report = json.loads(archive.read('Dogrulama/cpu/results.json'))
            snapshot = json.loads(archive.read('Dogrulama/source-manifest.json'))
            prior_root = str(Path(report['steps'][0]['command'][1]).parent)
            report = json.loads(json.dumps(report).replace(prior_root, str(original)))
            for row in report['steps']:
                for key in ('log', 'script'):
                    (original / row[key]).write_bytes(archive.read('Dogrulama/cpu/' + row[key]))
                group = original / 'runner-temp' / f"group-{row['index']:02d}"
                (group / 'runner').mkdir(parents=True)
                if row['index'] == 1:
                    # Synthetic retention marker only; never a CPU execution outcome.
                    (group / 'runner/retained-fixture.json').write_text('{"fixture_only": true}\n')
                row['retained_evidence'] = runner.cleanup_group(group, group.parent)
                (original / f"{row['index']:02d}.receipt.json").write_text(json.dumps(row))
        report.update(execution_root=str(original), source_root=report['steps'][0]['cwd'], workflow_path='workflow.yml')
        workflow = subprocess.check_output(['git', '-C', str(SOURCE), 'show',
                                           report['source_revision'] + ':.github/workflows/birim-testleri.yml'])
        (original / 'workflow.yml').write_bytes(workflow)
        for name in ('source-manifest.json', 'source-manifest-after.json'):
            (original / name).write_text(json.dumps(snapshot))
        (original / 'results.json').write_text(json.dumps(report))
        return original, report, snapshot

    def test_cpu_evidence_relocates_unchanged_after_original_directory_is_deleted(self):
        original, report, snapshot = self.cpu_relocation_fixture()
        before = self.evidence.validate_cpu(original / 'results.json', snapshot, report['source_tree'])
        copied = self.root / 'archive/Dogrulama/cpu';shutil.copytree(original, copied)
        expected = {path.relative_to(original).as_posix():path.read_bytes() for path in original.rglob('*') if path.is_file()}
        shutil.rmtree(original)
        self.assertFalse(original.exists())
        after = self.evidence.validate_cpu(copied / 'results.json', snapshot, report['source_tree'])
        self.assertEqual(before[0], after[0])
        self.assertEqual(expected, {path.relative_to(copied).as_posix():path.read_bytes() for path in copied.rglob('*') if path.is_file()})

    def test_cpu_recorded_execution_root_must_match_actual_argv_identity(self):
        original, report, snapshot = self.cpu_relocation_fixture()
        report['execution_root'] = str(self.root / 'unrelated-execution')
        (original / 'results.json').write_text(json.dumps(report))
        with self.assertRaises(RuntimeError):
            self.evidence.validate_cpu(original / 'results.json', snapshot, report['source_tree'])

    def test_native_inventory_is_nine_recipes_349_actual_compiles(self):
        native = self.evidence.load('v115_native_inventory_test', HERE / 'run_native.py')
        plan = native.commands(Path('/source'), Path('/tools'), Path('/output'), 'a'*40)
        self.assertEqual(len(plan), 9)
        self.assertEqual(native.EXPECTED_COMPILES['core'], 286)
        self.assertEqual(sum(row['expected_compile_invocations'] for row in plan), 349)
        self.assertEqual(native.MANIFEST_SHA256, 'b300b5af6b2056b64861c3bb0329fe3356e24cd2c4b45e9d78a9a7ec123b1ed6')

    def test_cpu_canonical_ids_unchanged_from_114(self):
        self.assertEqual((HERE / 'cpu_group_ids.json').read_bytes(),
                         (SOURCE / 'packaging/v114/cpu_group_ids.json').read_bytes())

    def test_vendor_probe_is_not_an_owned_replacement(self):
        owned = {path for rows in self.evidence.ROLE_PATHS.values() for path in rows}
        self.assertIn('opennr/nr_present_probe.exe', owned)
        self.assertNotIn('opennr/dlssnr-amd/nr_present_probe.exe', owned)
        self.assertEqual(self.evidence.ROLE_PATHS['nr-replay'],
                         ('Olcum-Araclari/NR-TEKRAR.exe', 'Teshis/NR-Tekrar/NR-TEKRAR.exe'))


if __name__ == '__main__':
    unittest.main()
