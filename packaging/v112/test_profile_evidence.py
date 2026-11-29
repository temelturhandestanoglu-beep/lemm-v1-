"""Unit fixtures test rejection gates; these are not installer execution proof."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import profile_evidence as evidence


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='profile-proof-unit-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        groups = json.loads((evidence.HERE / 'profile_case_ids.json').read_text())
        self.snapshot = {'revision': 'a' * 40, 'files': {name: 'b' * 64 for name in evidence.SOURCE_FILES}}
        self.snapshot['files'][evidence.IDS_PATH] = evidence.sha(evidence.HERE / 'profile_case_ids.json')
        def log(name, text):
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
            return {'log': name, 'log_sha256': evidence.sha(p)}
        self.report = {
            'schema': 1, 'passed': True, 'unit_fixture_only': True,
            'source_revision': self.snapshot['revision'],
            'source_sha256': {name: self.snapshot['files'][name] for name in evidence.SOURCE_FILES},
            'cases': [{'name': name, 'passed': True} for group in groups.values() for name in group],
            'base_transaction_sha256': evidence.BASE_TRANSACTION,
            'powershell_executed': True, 'powershell_version': '7.4.6', 'powershell_sha256': evidence.PWSH_SHA,
            'windows_game_executed': False, 'gpu_executed': False,
            'powershell_probe': {'argv': ['unit-fixture-pwsh'], 'exit_code': 0, 'version': '7.4.6',
                                 'sha256': evidence.PWSH_SHA, **log('powershell-version.log', '7.4.6\n')},
            'commands': [{'argv': ['unit-fixture-pwsh'], 'exit_code': code, 'powershell_executed': True,
                          'windows_executed': False, 'game_executed': False, 'gpu_executed': False,
                          **log(name, 'unit fixture only\n')} for name, code in evidence.COMMANDS.items()],
        }

    def validate(self, report=None):
        return evidence.validate(self.report if report is None else report, self.snapshot, self.root)

    def test_complete_bound_fixture(self):
        self.assertEqual(len(self.validate()), 9)

    def test_stale_revision_and_changed_source_rejected(self):
        for field in ('revision', 'hash', 'missing_source', 'case_inventory'):
            with self.subTest(field=field):
                report = copy.deepcopy(self.report)
                snapshot = copy.deepcopy(self.snapshot)
                if field == 'revision':
                    report['source_revision'] = 'c' * 40
                elif field == 'hash':
                    report['source_sha256'][next(iter(evidence.SOURCE_FILES))] = 'c' * 64
                elif field == 'missing_source':
                    report['source_sha256'].pop(next(iter(evidence.SOURCE_FILES)))
                else:
                    snapshot['files'][evidence.IDS_PATH] = 'd' * 64
                with self.assertRaises(ValueError):
                    evidence.validate(report, snapshot, self.root)

    def test_failed_partial_and_duplicate_cases_rejected(self):
        for mode in ('failed', 'partial', 'duplicate', 'empty'):
            with self.subTest(mode=mode):
                report = copy.deepcopy(self.report)
                if mode == 'failed': report['cases'][0]['passed'] = False
                elif mode == 'partial': report['cases'].pop()
                elif mode == 'duplicate': report['cases'][0] = report['cases'][1]
                else: report['cases'] = []
                with self.assertRaises(ValueError): self.validate(report)

    def test_missing_changed_and_unsafe_logs_rejected(self):
        report = copy.deepcopy(self.report)
        name = report['commands'][0]['log']
        (self.root / name).write_text('changed')
        with self.assertRaises(ValueError): self.validate(report)
        (self.root / name).unlink()
        with self.assertRaises(ValueError): self.validate(report)
        report['commands'][0]['log'] = '../outside.log'
        with self.assertRaises(ValueError): self.validate(report)

    def test_failed_partial_and_wrong_scope_commands_rejected(self):
        for mode in ('failed', 'partial', 'scope', 'probe', 'baseline'):
            with self.subTest(mode=mode):
                report = copy.deepcopy(self.report)
                if mode == 'failed': report['commands'][0]['exit_code'] = 3
                elif mode == 'partial': report['commands'].pop()
                elif mode == 'scope': report['commands'][0]['game_executed'] = True
                elif mode == 'probe': report['powershell_probe']['version'] = '0.0.0'
                else: report['base_transaction_sha256'] = 'd' * 64
                with self.assertRaises(ValueError): self.validate(report)


if __name__ == '__main__':
    unittest.main()
