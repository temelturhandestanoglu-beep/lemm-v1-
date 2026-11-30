#!/usr/bin/env python3
"""Boundary fixtures for E acceptance contracts, never product acceptance."""
import copy
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('v115_scope_tests', HERE / 'run_items.py')
runner = importlib.util.module_from_spec(spec); spec.loader.exec_module(runner)


class ItemScopeTests(unittest.TestCase):
    def test_unresolved_decisions_cannot_enable_acceptance(self):
        for config in ({}, {'schema': 1, 'ready': False}, {'schema': 1, 'ready': True, 'e5_included': None}):
            with self.subTest(config=config), self.assertRaises(RuntimeError):
                runner.EV.validate_integration(config)

    def test_positive_summary_cannot_hide_bad_case_identity_exit_or_count(self):
        contract = {'equals': {'passed': True, 'source_unchanged': True},
                    'collections': [{'path': 'cases', 'count': 2, 'identity': 'case',
                                     'ids': ['zero', 'enabled'], 'equals': {'exit_code': 0, 'equal': True}}]}
        result = {'passed': True, 'source_unchanged': True,
                  'cases': [{'case': 'zero', 'exit_code': 0, 'equal': True},
                            {'case': 'enabled', 'exit_code': 0, 'equal': True}]}
        self.assertEqual(runner.validate_result_contract(result, contract, {}), {'cases': 2})
        for mutation in ('missing', 'duplicate', 'exit', 'unequal', 'wrong_type', 'source'):
            bad = copy.deepcopy(result)
            if mutation == 'missing': bad['cases'].pop()
            elif mutation == 'duplicate': bad['cases'][1]['case'] = 'zero'
            elif mutation == 'exit': bad['cases'][1]['exit_code'] = 1
            elif mutation == 'unequal': bad['cases'][0]['equal'] = False
            elif mutation == 'wrong_type': bad['cases'][0]['exit_code'] = False
            else: bad['source_unchanged'] = False
            with self.subTest(mutation=mutation), self.assertRaises(RuntimeError):
                runner.validate_result_contract(bad, contract, {})

    def test_relocated_actual_log_bytes_are_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); log = root / 'actual.log'; log.write_bytes(b'Actual boundary log bytes\n')
            record = {'log': '/original/run/actual.log', 'sha256': hashlib.sha256(log.read_bytes()).hexdigest()}
            runner._verify_referenced_logs(record, root, Path('/original/run'))
            log.write_bytes(b'changed')
            with self.assertRaises(RuntimeError):
                runner._verify_referenced_logs(record, root, Path('/original/run'))


if __name__ == '__main__':
    unittest.main()
