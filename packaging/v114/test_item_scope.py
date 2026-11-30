#!/usr/bin/env python3
"""Boundary fixtures exercise C1-C4 evidence gates, never product acceptance."""
from __future__ import annotations
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import shutil
import inspect
import tempfile
from types import SimpleNamespace
import unittest

HERE = Path(__file__).resolve().parent
SOURCE = Path(os.environ.get('LEMMYLEVNI_TEST_SOURCE', HERE.parents[1]))
MODULES = Path(os.environ.get('LEMMYLEVNI_TEST_RUNNERS', HERE))
spec = importlib.util.spec_from_file_location('v114_item_runner_tests', MODULES / 'run_items.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
DECISIONS = [
    ('C1', 1, 'c67826189226e1ae2fea0f1ff6ad90181f73319d', 'c1-corrected'),
    ('C2', 2, 'b4c340913f96f1ff8377589b62de40b0307b41d4', 'c2-corrected'),
    ('C3', 1, '0f5b81f4a64b3aa105d7ba49ac1c22fd4f0c2319', 'c3'),
    ('C4', 2, '3a55a8ea63ba916fbafd7efb1ce11a595315b6e3', 'c4'),
]


class ItemAcceptanceScopeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='v114-item-gate-')
        self.addCleanup(temporary.cleanup);self.root = Path(temporary.name)
        self.revision = subprocess.check_output(['git', '-C', str(SOURCE), 'rev-parse', 'HEAD'], text=True).strip()
        self.terminal = {'schema': 1, 'items': []}
        for name, attempts, commit, suffix in DECISIONS:
            directory = SOURCE / ('docs/superpowers/evidence/2026-11-30-' + suffix)
            self.terminal['items'].append(dict(
                id=name, status='applied', acceptance_scope='full', limitations=[],
                why='Düzeltilmiş çevrimin kaydedilmiş kabul kararı.', summary_tr='Madde ' + name,
                acceptance_attempts=attempts, decision_commit=commit,
                evidence=[{'source': str(path), 'sha256': runner.sha(path)}
                          for path in sorted(directory.rglob('*')) if path.is_file()]))

    def validate(self):
        return runner.terminal_items(self.terminal, SOURCE, self.revision)

    def test_all_four_actual_accepted_decisions_have_separate_attempt_counts(self):
        items = self.validate()
        self.assertEqual([x['id'] for x in items], ['C1', 'C2', 'C3', 'C4'])
        self.assertEqual([x['acceptance_attempts'] for x in items], [1, 2, 1, 2])
        self.assertTrue(all(x['status'] == 'applied' for x in items))

    def test_old_c1_rejection_cannot_replace_corrected_acceptance(self):
        self.terminal['items'][0].update(status='rolled_back', acceptance_attempts=2,
            decision_commit='7a5d8319d1e409ce7bf64b42c4863de1c2fcceba')
        with self.assertRaises(RuntimeError):self.validate()

    def test_old_c2_and_c3_blocked_states_are_not_current_acceptance(self):
        for index in (1, 2):
            with self.subTest(index=index):
                before = copy.deepcopy(self.terminal)
                self.terminal['items'][index].update(status='blocked', acceptance_attempts=0)
                with self.assertRaises(RuntimeError):self.validate()
                self.terminal = before

    def test_historical_rejects_do_not_increment_corrected_c1_attempts(self):
        self.terminal['items'][0]['acceptance_attempts'] = 2
        with self.assertRaises(RuntimeError):self.validate()

    def test_acceptance_cannot_be_relabelled_or_given_a_fictitious_rollback(self):
        for key, value in [('acceptance_scope', 'partial'), ('rollback_origin', {'base_revision': '0'*40})]:
            before = copy.deepcopy(self.terminal)
            self.terminal['items'][2][key] = value
            with self.subTest(key=key), self.assertRaises(RuntimeError):self.validate()
            self.terminal = before

    def test_history_must_match_own_commit_and_complete_result_inventory(self):
        before = copy.deepcopy(self.terminal)
        self.terminal['items'][1]['evidence'] = self.terminal['items'][0]['evidence']
        with self.assertRaises(RuntimeError):self.validate()
        self.terminal = before
        self.terminal['items'][1]['evidence'] = [self.terminal['items'][1]['evidence'][0]]
        with self.assertRaises(RuntimeError):self.validate()

    def test_changed_history_hash_is_rejected(self):
        self.terminal['items'][1]['evidence'][0]['sha256'] = '0' * 64
        with self.assertRaises(RuntimeError):self.validate()

    def test_materialized_history_keeps_commit_path_and_hash_binding(self):
        materialized = runner.materialize(self.validate(), SOURCE, self.root)
        for item in materialized:
            self.assertNotIn('rollback', item)
            for ref in item['evidence']:
                self.assertEqual(ref['source_revision'], item['decision_commit'])
                self.assertEqual(runner.sha(self.root / ref['path']), ref['sha256'])
                raw = subprocess.check_output(['git', '-C', str(SOURCE), 'show',
                                              item['decision_commit'] + ':' + ref['source_path']])
                import hashlib
                self.assertEqual(hashlib.sha256(raw).hexdigest(), ref['sha256'])

    def test_final_plan_has_all_seven_actual_entrypoints_and_158_cases(self):
        specs = runner.test_specs(self.terminal['items'])
        self.assertEqual([(x['item'], x['script'], x['expected_cases']) for x in specs], [
            ('C1', 'tests/test_nr_present_cap114.py', 12),
            ('C2', 'tests/test_measure114.py', 15),
            ('C2', 'tests/test_measure_hooks114.py', 42),
            ('C3', 'tests/test_status_line114.py', 20),
            ('C4', 'tools/test-nr-colour-guard.py', 31),
            ('C4', 'tests/test_nr_chroma_config114.py', 31),
            ('D', 'tests/test_release_version114.py', 7)])
        args = SimpleNamespace(dxc=Path('/tools/dxc'), icd=Path('/tools/icd.json'))
        cap = runner.command_for(specs[0], SOURCE, self.root, args)
        self.assertEqual(cap[cap.index('--baseline-ref')+1], '89d2bd934c325ad486161dc25aedabfd2e3c32d0')
        colour = runner.command_for(specs[4], SOURCE, self.root, args)
        self.assertEqual(colour[colour.index('--baseline-chroma-zero')+1], str(self.root / 'inputs/chroma-zero-baseline.bin'))
        self.assertEqual(colour[colour.index('--dxc')+1], '/tools/dxc')
        self.assertEqual(colour[colour.index('--icd')+1], '/tools/icd.json')
        version = runner.command_for(specs[-1], SOURCE, self.root, args)
        self.assertIn('--out', version)
        self.assertEqual(sum(x['expected_cases'] for x in specs), 158)

    def retained_result(self, group, filename):
        history = {
            'present': 'c1-corrected/green.json',
            'measure': 'c2-corrected/attempt-2/measure-results.json',
            'hooks': 'c2-corrected/attempt-2/hooks-results.json',
            'status': 'c3/green/result.json',
            'colour': 'c4/attempt-2/colour-results.json',
            'config': 'c4/attempt-2/config-results.json',
        }
        result = runner.read(SOURCE / ('docs/superpowers/evidence/2026-11-30-' + history[group]))
        if group == 'present':original = Path(result['builds']['current']['log']).parent.parent
        elif group == 'measure':original = Path(result['commands'][0]['command'][-1]).parent
        elif group == 'hooks':original = Path(result['build']['command'][-1]).parent
        elif group == 'status':original = Path(result['compiles']['formatter']['log']).parent
        elif group == 'colour':original = Path(next(x for x in result['commands'] if x['name']=='software-vulkan')['command'][0]).parent
        else:original = Path(result['builds']['config']['log']).parent
        # Historical artifact bytes are a positive control for the validator.
        # Copy/rebase only a temporary validator fixture; never claim a new run.
        target = self.root / 'runs' / group;target.mkdir(parents=True, exist_ok=True)
        for source in runner.artifact_paths(original):
            destination = target / source.relative_to(original);destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
        result = json.loads(json.dumps(result).replace(str(original), str(target)))
        if group == 'colour':
            baseline = Path(result['chroma_zero_baseline']['path'])
            copied = self.root / 'inputs/chroma-zero-baseline.bin';copied.parent.mkdir(exist_ok=True)
            shutil.copyfile(baseline, copied);result['chroma_zero_baseline']['path'] = str(copied)
        log = self.root / 'run.log';log.write_text('Validator boundary fixture using retained historical bytes; no product execution.\n')
        spec = next(x for x in runner.test_specs(self.terminal['items']) if x['format'] == group)
        destination = target / filename;destination.write_text(json.dumps(result))
        observed = runner.validate_test_result(spec, target, log)
        self.assertEqual(observed['passed_cases'], spec['expected_cases'])
        return spec, target, log, result

    def broken_result(self, group, filename, transform):
        spec, target, log, result = self.retained_result(group, filename)
        transform(result);(target / filename).write_text(json.dumps(result))
        with self.assertRaises(RuntimeError):runner.validate_test_result(spec, target, log)

    def test_real_item_results_relocate_byte_identically_without_original_files(self):
        controls = [self.retained_result(group, 'result.json' if group=='status' else 'results.json')
                    for group in ('present', 'measure', 'hooks', 'status', 'colour', 'config')]
        archive_temp = tempfile.TemporaryDirectory(prefix='v114-item-archive-');self.addCleanup(archive_temp.cleanup)
        copied = Path(archive_temp.name) / 'Dogrulama/items';shutil.copytree(self.root, copied)
        before = {path.relative_to(self.root).as_posix():runner.sha(path) for path in self.root.rglob('*') if path.is_file()}
        shutil.rmtree(self.root)
        self.assertFalse(self.root.exists())
        for spec, original_run, _, result in controls:
            with self.subTest(group=spec['format']):
                run = copied / original_run.relative_to(self.root)
                # Compatibility dispatch makes the pre-fix RED hit its actual
                # absolute-path failure, not a missing-keyword TypeError.
                kwargs = {'original_run_dir': original_run} if 'original_run_dir' in inspect.signature(runner.validate_test_result).parameters else {}
                actual = runner.validate_test_result(spec, run, copied/'run.log', **kwargs)
                self.assertEqual(actual['passed_cases'], spec['expected_cases'])
        self.assertEqual(before, {path.relative_to(copied).as_posix():runner.sha(path) for path in copied.rglob('*') if path.is_file()})

    def test_item_mapping_rejects_escape_or_mismatched_original_root(self):
        spec, original, log, result = self.retained_result('status', 'result.json')
        archive_temp = tempfile.TemporaryDirectory(prefix='v114-map-boundary-');self.addCleanup(archive_temp.cleanup)
        copied = Path(archive_temp.name) / 'status';shutil.copytree(original, copied)
        for value in (str(original.parent/'foreign/menu-compile.log'), str(original)+'/../status/menu-compile.log'):
            altered = copy.deepcopy(result);altered['compiles']['menu']['log'] = value
            (copied/'result.json').write_text(json.dumps(altered))
            kwargs = {'original_run_dir': original} if 'original_run_dir' in inspect.signature(runner.validate_test_result).parameters else {}
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                runner.validate_test_result(spec, copied, log, **kwargs)

    def test_c1_success_flag_cannot_hide_missing_or_unequal_126_baseline_comparisons(self):
        self.broken_result('present', 'results.json', lambda r:r['comparisons'].pop())
        self.broken_result('present', 'results.json', lambda r:r['comparisons'][0]['baseline'].update(observed={'invented': True}))

    def test_c2_success_flag_cannot_hide_duplicate_case_or_nonzero_actual_command(self):
        self.broken_result('measure', 'results.json', lambda r:r['cases'].__setitem__(1, r['cases'][0]))
        self.broken_result('measure', 'results.json', lambda r:r['commands'][1].update(exit_code=1))
        self.broken_result('hooks', 'results.json', lambda r:r['cases'][0].update(passed=False))

    def test_c3_result_singular_name_and_all_twenty_executed_cases_are_required(self):
        self.broken_result('status', 'result.json', lambda r:r['executed'].pop())
        self.broken_result('status', 'result.json', lambda r:r['compiles']['menu'].update(exit_code=1))

    def test_c4_requires_actual_pinned_baseline_byte_comparison(self):
        self.broken_result('colour', 'results.json', lambda r:r.pop('chroma_zero_baseline'))
        self.broken_result('colour', 'results.json', lambda r:r['chroma_zero_baseline'].update(equal=False))

    def test_c4_config_cannot_hide_missing_case_or_nonzero_exit(self):
        self.broken_result('config', 'results.json', lambda r:r['cases'].pop())
        self.broken_result('config', 'results.json', lambda r:r['cases'][0].update(exit_code=1))

    def test_result_source_hash_cannot_be_empty_or_mismatch_final_snapshot(self):
        self.broken_result('hooks', 'results.json', lambda r:r.update(source_sha256={}))

    def test_schema_covers_terminal_and_final_reports(self):
        schema = runner.read(MODULES / 'items.schema.json')
        import jsonschema
        jsonschema.Draft202012Validator.check_schema(schema)
        terminal_validator = jsonschema.Draft202012Validator(schema['$defs']['terminal'])
        terminal_validator.validate(self.terminal)
        bad = copy.deepcopy(self.terminal);bad['items'][0]['status'] = 'blocked'
        self.assertTrue(list(terminal_validator.iter_errors(bad)))
        self.assertIn('final_report', schema['$defs'])


if __name__ == '__main__':unittest.main()
