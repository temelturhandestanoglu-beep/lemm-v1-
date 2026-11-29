#!/usr/bin/env python3
"""Exercise package preservation and current-versus-inherited provenance guards."""
from __future__ import annotations

import copy
import importlib.util
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
MODULE = HERE / 'release.py'
release = None
if MODULE.is_file():
    spec = importlib.util.spec_from_file_location('daniel_carrier_release_test', MODULE)
    release = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(release)


def identity(size, digit):
    return {'bytes': size, 'sha256': digit * 64, 'architecture': 'data', 'exports_sha256': ''}


class PreservationTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(release, 'the carrier-only package assembler is missing')
        self.old = {
            'opennr/MochizukiNative.dll': identity(7, '1'),
            'opennr/OptiScaler.dll': identity(8, '2'),
            'installer/h024/layout.ps1': identity(9, '3'),
            'evidence/hf7full/native-build.json': identity(10, '4'),
        }
        self.new = copy.deepcopy(self.old)
        self.new['opennr/MochizukiNative.dll'] = identity(11, '5')
        self.new['evidence/daniel-carrier/native-build.json'] = identity(12, '6')
        self.added = {'evidence/daniel-carrier/native-build.json'}

    def test_only_new_native_and_declared_evidence_may_differ(self):
        receipt = release.preservation(self.old, self.new, self.added)
        self.assertEqual(set(receipt['changed']), {'opennr/MochizukiNative.dll'})
        self.assertEqual(receipt['changed']['opennr/MochizukiNative.dll']['before'],
                         {'bytes': 7, 'sha256': '1' * 64})
        self.assertEqual(receipt['protected']['opennr/OptiScaler.dll'],
                         {'bytes': 8, 'sha256': '2' * 64})

    def test_protected_core_or_installer_or_historical_evidence_cannot_change(self):
        for name in ('opennr/OptiScaler.dll', 'installer/h024/layout.ps1',
                     'evidence/hf7full/native-build.json'):
            with self.subTest(name=name):
                changed = copy.deepcopy(self.new)
                changed[name]['sha256'] = 'f' * 64
                with self.assertRaisesRegex(ValueError, 'protected'):
                    release.preservation(self.old, changed, self.added)

    def test_byte_count_mismatch_cannot_hide_behind_reused_digest(self):
        self.new['opennr/OptiScaler.dll']['bytes'] += 1
        with self.assertRaisesRegex(ValueError, 'protected'):
            release.preservation(self.old, self.new, self.added)

    def test_missing_baseline_member_and_undeclared_addition_are_rejected(self):
        del self.new['installer/h024/layout.ps1']
        with self.assertRaisesRegex(ValueError, 'inventory'):
            release.preservation(self.old, self.new, self.added)
        self.new = copy.deepcopy(self.old)
        self.new['unexpected.dll'] = identity(1, '9')
        with self.assertRaisesRegex(ValueError, 'inventory'):
            release.preservation(self.old, self.new, set())

    def test_current_metadata_is_detached_from_protected_hardlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            base, stage = Path(directory) / 'base', Path(directory) / 'stage'
            base.mkdir(); stage.mkdir()
            for name in ('BUILD-INFO.json', 'opennr/OptiScaler.dll'):
                path = base / name; path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'original')
            release.hf7.stage_files(base, stage, ('BUILD-INFO.json', 'opennr/OptiScaler.dll'), release.CHANGED)
            (stage / 'BUILD-INFO.json').write_bytes(b'new metadata')
            self.assertEqual((base / 'BUILD-INFO.json').read_bytes(), b'original')
            self.assertEqual((stage / 'opennr/OptiScaler.dll').read_bytes(), b'original')


class MetadataTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(release, 'the carrier-only package assembler is missing')
        self.base_revision = 'd38da913800c079f1072d9fb8761a101818a56cc'
        self.revision = 'a' * 40
        self.tree = 'b' * 40
        self.native = {**identity(99, '9'), 'architecture': 'x64',
                       'exports_sha256': 'bf266862a86e00d9701ddeb721a401a6481eca3a631b47360c1bb2ab7d0559a5'}
        old_native = {**identity(7, '1'), 'architecture': 'x64',
                      'exports_sha256': self.native['exports_sha256']}
        self.catalog = {'schema': 1, 'source_revision': self.base_revision, 'components': [
            {'id': 'mochi', 'quality': 'unchanged', 'native_build': {'old': True}, 'files': [
                {'source': 'opennr/MochizukiNative.dll', 'path': 'dlssnr-amd/lemmylevni/MochizukiNative.dll', **old_native},
                {'source': 'models/model.bin', 'path': 'models/model.bin', **identity(1000, '3')}]},
        ]}
        self.info = {
            'source_revision': self.base_revision, 'binary_source_revision': self.base_revision,
            'installer_source_revision': self.base_revision, 'rebuilt_components': ['core', 'host', 'dxgi', 'native'],
            'payload_roles': {role: {'path': name, 'source_revision': self.base_revision, 'rebuilt': True,
                                    **(old_native if role == 'native' else identity(8, '2'))}
                              for role, name in [('core', 'opennr/OptiScaler.dll'), ('host', 'opennr/x86/OptiScalerDx9Host.exe'),
                                                 ('dxgi', 'opennr/x86/dxgi.dll'), ('native', 'opennr/MochizukiNative.dll')]},
            'builds': {'core': {'source_revision': self.base_revision, 'passed': True}, 'native': {'old': True}},
            'optiscaler_build': {'source_revision': self.base_revision, 'passed': True},
            'mochi_native_build': {'old': True},
            'helper_host': {'source_revision': self.base_revision, 'rebuilt': True},
            'x86_transport': [{'source_revision': self.base_revision, 'rebuilt': True}],
            'historical_provenance': {'source_revision': 'c' * 40, 'validated': True},
        }
        self.report = {'source_revision': self.revision, 'passed': True, 'physical_gpu_tested': False}
        self.proof = {'case_count': 24, 'source_matches_revision': True,
                      'windows_executed': False, 'gpu_executed': False, 'real_host_executed': False}

    def test_only_native_gets_new_binary_revision_and_current_rebuild_flag(self):
        catalog_before, info_before = copy.deepcopy(self.catalog), copy.deepcopy(self.info)
        catalog, info, tests = release.metadata(self.catalog, self.info, self.revision, self.tree,
                                                self.report, self.native, self.proof, 'd' * 64)
        self.assertEqual(self.catalog, catalog_before)
        self.assertEqual(self.info, info_before)
        self.assertEqual(info['rebuilt_components'], ['native'])
        for role in ('core', 'host', 'dxgi'):
            self.assertEqual(info['payload_roles'][role]['source_revision'], self.base_revision)
            self.assertIs(info['payload_roles'][role]['rebuilt'], False)
        self.assertEqual(info['payload_roles']['native']['source_revision'], self.revision)
        self.assertEqual(info['builds']['core'], info_before['builds']['core'])
        self.assertEqual(info['optiscaler_build'], info_before['optiscaler_build'])
        self.assertEqual(info['historical_provenance'], info_before['historical_provenance'])
        self.assertEqual(catalog['components'][0]['files'][1], catalog_before['components'][0]['files'][1])
        self.assertEqual(catalog['components'][0]['quality'], 'unchanged')
        self.assertEqual(catalog['components'][0]['files'][0]['sha256'], '9' * 64)
        self.assertEqual(info['installer_source_revision'], self.base_revision)

    def test_current_claims_do_not_promote_cpu_isolation_to_game_fix(self):
        catalog, info, tests = release.metadata(self.catalog, self.info, self.revision, self.tree,
                                                self.report, self.native, self.proof, 'd' * 64)
        for current in (catalog['release_scope'], info['release_scope'], tests['release_scope']):
            for key in ('physical_game_verified', 'observed_5060_dx9_fixed', 'new_f5_features'):
                self.assertIs(current[key], False)
        self.assertIs(tests['physical_gpu_executed'], False)
        self.assertIs(tests['game_executed'], False)
        self.assertIs(tests['full_current_cpu_workflow_executed'], False)
        self.assertIs(tests['stability_guaranteed'], False)


class InputGuardTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(release, 'the carrier-only package assembler is missing')

    def test_output_may_not_replace_or_contain_an_immutable_input(self):
        self.assertTrue(hasattr(release, 'validate_outputs'), 'immutable output validation is missing')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base, build, tests = (root / name for name in ('base', 'native', 'tests'))
            for path in (base, build, tests): path.mkdir()
            for output in (base, base / 'inside', root):
                with self.subTest(output=output), self.assertRaisesRegex(ValueError, 'overlap|exists'):
                    release.validate_outputs(output, None, (base, build, tests))
            release.validate_outputs(root / 'new-package', None, (base, build, tests))

    def test_regression_logs_cannot_be_replaced_after_the_runner_receipt(self):
        self.assertTrue(hasattr(release, 'validate_case_logs'), 'regression log validation is missing')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'compile.log').write_bytes(b'compiled\n')
            (path / 'preloaded-carrier.log').write_bytes(b'PASS\n')
            report = {
                'compile_exit_code': 0, 'process_exit_code': 0, 'passed': True,
                'cases': [{'case': 'preloaded-carrier', 'exit_code': 0, 'output': 'PASS\n'}],
                'log_sha256': {name: hashlib.sha256((path / name).read_bytes()).hexdigest()
                               for name in ('compile.log', 'preloaded-carrier.log')},
            }
            self.assertEqual(set(release.validate_case_logs(report, path, {'preloaded-carrier'})),
                             {'compile.log', 'preloaded-carrier.log'})
            (path / 'preloaded-carrier.log').write_bytes(b'FAIL\n')
            with self.assertRaisesRegex(ValueError, 'log'):
                release.validate_case_logs(report, path, {'preloaded-carrier'})

    def test_failed_or_missing_required_case_cannot_be_packaged_as_passing(self):
        self.assertTrue(hasattr(release, 'validate_case_logs'), 'regression case validation is missing')
        with tempfile.TemporaryDirectory() as directory:
            report = {'compile_exit_code': 0, 'process_exit_code': 0, 'passed': True,
                      'cases': [], 'log_sha256': {}}
            with self.assertRaisesRegex(ValueError, 'case'):
                release.validate_case_logs(report, Path(directory), {'late-carrier'})
            report.update(passed=False, process_exit_code=1)
            with self.assertRaisesRegex(ValueError, 'passing'):
                release.validate_case_logs(report, Path(directory), set())


if __name__ == '__main__':
    unittest.main()
