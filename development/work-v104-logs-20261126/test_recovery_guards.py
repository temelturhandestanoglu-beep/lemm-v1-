#!/usr/bin/env python3
"""Exercise the actual recovery helpers without changing the product checkout."""
from pathlib import Path
import argparse
import base64
import copy
import hashlib
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
import apply_delta as recovery
import common

HERE = Path(__file__).resolve().parent


def digest(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


class SpecGuards(unittest.TestCase):
    def setUp(self):
        self.spec = json.loads((HERE / 'source.json').read_text(encoding='utf-8'))

    def test_frozen_spec_is_accepted(self):
        self.assertIs(recovery.validate_recovery_spec(self.spec), self.spec)

    def test_version_parent_workflow_and_pin_mutations_are_rejected(self):
        mutations = [
            ('product_version', '1.02'), ('release_build', 'final'),
            ('release_channel', 'stable'), ('release_channel', 'candidate'), ('delivery_blocked', False), ('finalized', False),
            ('parent_control_commit', '0' * 40), ('parent_control_tree', '0' * 40),
            ('preserve_parent_control_tree', False), ('expected_cpu_groups', 43),
            ('build_script', 'packaging/v102/build-product.sh'),
            ('cpu_workflow_sha256', 'bad'),
        ]
        for key, value in mutations:
            with self.subTest(key=key):
                broken = copy.deepcopy(self.spec)
                broken[key] = value
                with self.assertRaises(ValueError):
                    recovery.validate_recovery_spec(broken)
        for identity in ('previous_product', 'product'):
            for key, value in (('revision', '0' * 40), ('history_shallow', True),
                               ('reachable_commits', 0), ('tracked_files', True),
                               ('file_content_bytes', 0), ('canonical_manifest_sha256', 'bad')):
                with self.subTest(identity=identity, key=key):
                    broken = copy.deepcopy(self.spec)
                    broken[identity][key] = value
                    with self.assertRaises(ValueError):
                        recovery.validate_recovery_spec(broken)

    def test_fragment_geometry_mutations_are_rejected(self):
        for change in ('count', 'raw_size', 'path', 'decoded_size', 'encoded_size', 'sha'):
            with self.subTest(change=change):
                broken = copy.deepcopy(self.spec)
                delta = broken['delta']
                if change == 'count':
                    delta['parts'].pop()
                elif change == 'raw_size':
                    delta['raw_part_bytes'] = 4096
                elif change == 'path':
                    delta['parts'][0]['path'] = '../part-000.b64'
                elif change == 'decoded_size':
                    delta['parts'][0]['decoded']['bytes'] -= 1
                elif change == 'encoded_size':
                    delta['parts'][0]['encoded']['bytes'] -= 1
                else:
                    delta['parts'][0]['decoded']['sha256'] = 'bad'
                with self.assertRaises(ValueError):
                    recovery.validate_recovery_spec(broken)


class FragmentGuards(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='v104-fragment-guards-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.parts = self.root / 'parts'
        self.parts.mkdir()
        self.raw = bytes(range(256)) * 32 + b'final-fragment'
        self.record = dict(name='target-1.04-after-v102.bundle', ref='HEAD',
                           **digest(self.raw), parts=[])
        for index, start in enumerate(range(0, len(self.raw), 8192)):
            decoded = self.raw[start:start + 8192]
            encoded = base64.b64encode(decoded)
            name = f'part-{index:03d}.b64'
            (self.parts / name).write_bytes(encoded)
            self.record['parts'].append(dict(path=name, encoded=digest(encoded), decoded=digest(decoded)))
        self.output = self.root / self.record['name']

    def materialize(self):
        return common.materialize_bundle(self.parts, self.record, self.output)

    def test_exact_fragments_materialize(self):
        self.assertEqual(self.materialize().read_bytes(), self.raw)

    def test_encoded_corruption_is_rejected(self):
        path = self.parts / self.record['parts'][0]['path']
        data = path.read_bytes()
        path.write_bytes(b'!' + data[1:])
        with self.assertRaises(ValueError):
            self.materialize()
        self.assertFalse(self.output.exists())

    def test_invalid_base64_with_matching_encoded_hash_is_rejected(self):
        path = self.parts / self.record['parts'][0]['path']
        broken = b'!' + path.read_bytes()[1:]
        path.write_bytes(broken)
        self.record['parts'][0]['encoded'] = digest(broken)
        with self.assertRaises(ValueError):
            self.materialize()

    def test_valid_base64_with_wrong_decoded_hash_is_rejected(self):
        path = self.parts / self.record['parts'][0]['path']
        broken = base64.b64encode(b'x' + self.raw[1:8192])
        path.write_bytes(broken)
        self.record['parts'][0]['encoded'] = digest(broken)
        with self.assertRaises(ValueError):
            self.materialize()

    def test_wrong_complete_hash_is_rejected(self):
        self.record['sha256'] = '0' * 64
        with self.assertRaises(ValueError):
            self.materialize()

    def test_wrong_decoded_count_is_rejected(self):
        self.record['parts'][0]['decoded']['bytes'] += 1
        with self.assertRaises(ValueError):
            self.materialize()

    def test_missing_fragment_is_rejected(self):
        (self.parts / self.record['parts'][-1]['path']).unlink()
        with self.assertRaises(ValueError):
            self.materialize()

    def test_fragment_order_is_rejected(self):
        self.record['parts'].reverse()
        with self.assertRaises(ValueError):
            self.materialize()

    def test_linked_fragment_is_rejected(self):
        fragment = self.parts / self.record['parts'][0]['path']
        external = self.root / 'fragment-copy'
        fragment.rename(external)
        fragment.symlink_to(external)
        with self.assertRaises(ValueError):
            self.materialize()

    def test_existing_output_is_preserved(self):
        self.output.write_bytes(b'keep-existing')
        with self.assertRaises(ValueError):
            self.materialize()
        self.assertEqual(self.output.read_bytes(), b'keep-existing')

    def test_oversize_bundle_is_rejected(self):
        self.record['bytes'] = 16 * 1024 * 1024 + 1
        with self.assertRaises(ValueError):
            self.materialize()


class ReceiptGuards(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='v104-receipt-guards-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.repo = self.root / 'source'
        self.repo.mkdir()
        self.receipt = self.root / 'receipt.json'

    def test_new_external_receipt_is_published(self):
        recovery.publish_receipt(self.receipt, {'passed': True}, self.repo)
        self.assertEqual(json.loads(self.receipt.read_text()), {'passed': True})

    def test_source_internal_receipt_is_rejected(self):
        with self.assertRaises(ValueError):
            recovery.receipt_destination(self.repo / 'receipt.json', self.repo)

    def test_existing_receipt_is_preserved(self):
        self.receipt.write_bytes(b'keep-existing')
        with self.assertRaises(ValueError):
            recovery.publish_receipt(self.receipt, {'passed': True}, self.repo)
        self.assertEqual(self.receipt.read_bytes(), b'keep-existing')

    def test_final_link_is_rejected(self):
        self.receipt.symlink_to(self.root / 'absent-target')
        with self.assertRaises(ValueError):
            recovery.receipt_destination(self.receipt, self.repo)

    def test_linked_parent_is_rejected(self):
        alias = self.root / 'alias'
        alias.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            recovery.receipt_destination(alias / 'receipt.json', self.repo)

    def test_parent_alias_is_rejected(self):
        with self.assertRaises(ValueError):
            recovery.receipt_destination(self.root / 'unused/../receipt.json', self.repo)

    def test_concurrent_receipt_winner_is_preserved(self):
        real_link = os.link

        def concurrent_writer(source, destination):
            Path(destination).write_bytes(b'concurrent-winner')
            return real_link(source, destination)

        with mock.patch.object(recovery.os, 'link', side_effect=concurrent_writer):
            with self.assertRaises(FileExistsError):
                recovery.publish_receipt(self.receipt, {'passed': True}, self.repo)
        self.assertEqual(self.receipt.read_bytes(), b'concurrent-winner')


class HistoryGuards(unittest.TestCase):
    def test_actual_history_must_be_complete_and_match_count(self):
        expected = {'history_shallow': False, 'reachable_commits': 270}
        for actual in ({'history_shallow': True, 'reachable_commits': 270},
                       {'history_shallow': False, 'reachable_commits': 269}):
            with self.subTest(actual=actual):
                with mock.patch.object(recovery, 'verify_identity', return_value=actual):
                    with self.assertRaises(ValueError):
                        recovery.verify_full_history(Path('/unused'), expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = dict(passed=result.wasSuccessful(), tests=result.testsRun,
                  failures=len(result.failures), errors=len(result.errors),
                  actual_helpers_tested=['apply_delta.py', 'common.py'],
                  scope='Portable recovery guard tests; independent Git restore is recorded separately',
                  native_build_executed=False, physical_gpu_executed=False)
    if args.report:
        common.write_json(args.report, report)
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
