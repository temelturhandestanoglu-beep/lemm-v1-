#!/usr/bin/env python3
"""Boundary tests: release gates must reject incomplete or unrelated evidence."""
from __future__ import annotations

import importlib.util
import os
import json
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class EvidenceBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='v114-evidence-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        spec = importlib.util.spec_from_file_location('v114_evidence', Path(os.environ.get('LEMMYLEVNI_TEST_RUNNERS', HERE)) / 'evidence.py')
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
        path = self.root / 'items.json'
        path.write_text(json.dumps({'schema': 1, 'passed': True, 'source_revision': 'a' * 40,
                                   'source_tree': 'b' * 40, 'source_unchanged': True, 'items': []}))
        with self.assertRaisesRegex(RuntimeError, 'C1|C4|items'):
            self.evidence.validate_items(path, {'revision': 'a' * 40, 'files': {}}, 'b' * 40)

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

    def test_native_inventory_is_nine_recipes_349_actual_compiles(self):
        native = self.evidence.load('v114_native_inventory_test', HERE / 'run_native.py')
        plan = native.commands(Path('/source'), Path('/tools'), Path('/output'), 'a'*40)
        self.assertEqual(len(plan), 9)
        self.assertEqual(native.EXPECTED_COMPILES['core'], 286)
        self.assertEqual(sum(row['expected_compile_invocations'] for row in plan), 349)
        self.assertEqual(native.MANIFEST_SHA256, 'b300b5af6b2056b64861c3bb0329fe3356e24cd2c4b45e9d78a9a7ec123b1ed6')

    def test_cpu_canonical_ids_unchanged_from_113(self):
        self.assertEqual((HERE / 'cpu_group_ids.json').read_bytes(),
                         (HERE.parent / 'v113/cpu_group_ids.json').read_bytes())

    def test_vendor_probe_is_not_an_owned_replacement(self):
        owned = {path for rows in self.evidence.ROLE_PATHS.values() for path in rows}
        self.assertIn('opennr/nr_present_probe.exe', owned)
        self.assertNotIn('opennr/dlssnr-amd/nr_present_probe.exe', owned)
        self.assertEqual(self.evidence.ROLE_PATHS['nr-replay'],
                         ('Olcum-Araclari/NR-TEKRAR.exe', 'Teshis/NR-Tekrar/NR-TEKRAR.exe'))


if __name__ == '__main__':
    unittest.main()
