"""Source restore and final ZIP/installer evidence boundaries on disposable fixtures."""
from __future__ import annotations
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)


class SourceContracts(unittest.TestCase):
    def setUp(self):
        self.m = load('v236_source_archive_test', HERE / 'source_archive.py')
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name); self.repo = self.work / 'repo'; self.repo.mkdir()
        subprocess.run(['git', 'init', '-q', str(self.repo)], check=True)
        put(self.repo / 'OptiScaler/resource.h', b'#define VER_FORK_VERSION "2.3.6"\n#define VER_FORK_RELEASE_BUILD "final"\n')
        put(self.repo / 'readable.txt', b'readable source fixture\n')
        self.commit()

    def commit(self):
        subprocess.run(['git', '-C', str(self.repo), 'add', '.'], check=True)
        subprocess.run(['git', '-C', str(self.repo), '-c', 'user.name=Fixture', '-c', 'user.email=fixture@invalid',
                        'commit', '-qm', 'Disposable fixture'], check=True)
        self.revision = subprocess.check_output(['git', '-C', str(self.repo), 'rev-parse', 'HEAD']).decode().strip()

    def test_source_archive_restores_exact_commit_tree_and_bytes_offline(self):
        archive = self.work / 'source.zip'
        record = self.m.source_archive(self.repo, self.revision, archive)
        self.assertEqual(record['product_version'], '2.3.6')
        self.assertEqual(record['revision'], self.revision)
        unpacked = self.work / 'unpacked'
        with zipfile.ZipFile(archive) as stream:
            stream.extractall(unpacked)
        root = unpacked / 'Lemmylevni-2.3.6-final-Kaynak'
        restored = self.work / 'restored'
        result = subprocess.run([sys.executable, '-B', str(root / 'restore.py'), '--out', str(restored)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        got = json.loads(result.stdout)
        self.assertEqual(got['revision'], record['revision'])
        self.assertEqual(got['tree'], record['tree'])
        self.assertEqual((restored / 'readable.txt').read_bytes(), b'readable source fixture\n')

    def test_source_archive_rejects_old_version_and_existing_output(self):
        archive = self.work / 'existing.zip'; archive.write_bytes(b'keep this file')
        with self.assertRaisesRegex(ValueError, 'already exists'):
            self.m.source_archive(self.repo, self.revision, archive)
        self.assertEqual(archive.read_bytes(), b'keep this file')
        put(self.repo / 'OptiScaler/resource.h', b'#define VER_FORK_VERSION "2.3.1"\n#define VER_FORK_RELEASE_BUILD "final"\n')
        self.commit()
        with self.assertRaisesRegex(RuntimeError, '2.3.6'):
            self.m.source_archive(self.repo, self.revision, self.work / 'wrong.zip')
        self.assertFalse((self.work / 'wrong.zip').exists())

    def test_cpu_runner_executes_new_workflow_steps_and_keeps_failed_evidence(self):
        workflow = self.repo / '.github/workflows/birim-testleri.yml'
        for failure in (False, True):
            first = 'exit 5' if failure else 'echo new-AL2'
            text = ('jobs:\n  test:\n    steps:\n      - name: New AL2\n        run: ' + first
                    + '\n      - name: New NR and FG\n        run: echo new-NR-FG\n')
            put(workflow, text.encode()); self.commit()
            out = self.work / ('cpu-failed' if failure else 'cpu-passed')
            result = subprocess.run([sys.executable, '-B', str(HERE / 'run_cpu.py'), '--repo', str(self.repo),
                                     '--out', str(out)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1 if failure else 0, result.stderr)
            report = json.loads((out / 'results.json').read_bytes())
            self.assertEqual(report['version'], '2.3.6')
            self.assertEqual(report['source_commit'], self.revision)
            self.assertEqual(report['passed'], not failure)
            self.assertEqual([row['name'] for row in report['steps']], ['New AL2', 'New NR and FG'])
            self.assertEqual([row['exit'] for row in report['steps']], [5 if failure else 0, 0])
            for row in report['steps']:
                for field in ('script', 'log'):
                    data = (out / row[field]).read_bytes()
                    self.assertEqual(hashlib.sha256(data).hexdigest(), row[field + '_sha256'])
            self.assertTrue(report['source_unchanged'])
            self.assertFalse(report['physical_gpu_executed'])


class FinalDeliveryContracts(unittest.TestCase):
    def setUp(self):
        self.m = load('v236_finalize_test', HERE / 'finalize.py')
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def test_zip_reopens_all_bytes_with_deterministic_metadata(self):
        tree = self.work / 'package'
        put(tree / 'KUR.bat', b'installer fixture\r\n')
        put(tree / 'nested/file.bin', bytes(range(256)))
        inventory = self.m.file_inventory(tree)
        one, two = self.work / 'one.zip', self.work / 'two.zip'
        self.m.write_zip(tree, one, inventory); self.m.verify_zip(one, inventory)
        self.m.write_zip(tree, two, inventory); self.m.verify_zip(two, inventory)
        self.assertEqual(one.read_bytes(), two.read_bytes())
        wrong = copy.deepcopy(inventory); wrong['KUR.bat']['sha256'] = '0' * 64
        with self.assertRaisesRegex(RuntimeError, 'ZIP file identity'):
            self.m.verify_zip(one, wrong)

    def test_zip_rejects_extra_missing_and_changed_source_bytes(self):
        tree = self.work / 'package'; put(tree / 'a.txt', b'old')
        inventory = self.m.file_inventory(tree)
        put(tree / 'a.txt', b'changed')
        with self.assertRaisesRegex(RuntimeError, 'source changed'):
            self.m.write_zip(tree, self.work / 'changed.zip', inventory)
        put(tree / 'a.txt', b'old')
        archive = self.work / 'extra.zip'; self.m.write_zip(tree, archive, inventory)
        with zipfile.ZipFile(archive, 'a') as stream:
            stream.writestr('Lemmylevni-2.3.6-final/extra', b'extra')
        with self.assertRaisesRegex(RuntimeError, 'ZIP inventory'):
            self.m.verify_zip(archive, inventory)

    def installer_report(self):
        identity = dict(source_revision='a' * 40, manifest_sha256='1' * 64, critical_sha256='2' * 64,
                        source_manifest_sha256='3' * 64, file_inventory_sha256='4' * 64, files=10, bytes=100)
        cases = sorted(self.m.installer.MATRIX_CASES)
        result = dict(schema=1, version='2.3.6', source_revision='a' * 40, passed=True, fixture_payload=False,
                      input_immutable=True, powershell_executed=True, windows_executed=False,
                      gpu_executed=False, game_executed=False, expected_cases=cases,
                      cases=[dict(name=name, passed=True) for name in cases],
                      anr_update=dict(baseline_product_version='2.3.1', package_identity=identity,
                          baseline_manifest_sha256=self.m.builder.baseline.MANIFEST_SHA256,
                          baseline_source_revision=self.m.builder.baseline.REVISION,
                          whole_set_verified=True, core_changed=True, files=32, added_runtime_files=0),
                      commands=[dict(name=name, exit_code=1 if name.startswith(('missing-', 'tampered-', 'mixed-')) else 0,
                                     log=name + '.log') for name in cases])
        for command in result['commands']:
            put(self.work / 'matrix' / command['log'], b'actual command output fixture\n')
        self.m.builder.write(self.work / 'matrix/results.json', result)
        self.m.installer.seal_evidence(self.work / 'matrix')
        return result, identity

    def test_full_installer_evidence_binds_current_package_and_logs(self):
        report, identity = self.installer_report()
        self.m.verify_installer_evidence(self.work / 'matrix', identity)
        put(self.work / 'matrix' / report['commands'][0]['log'], b'tampered log')
        with self.assertRaisesRegex(RuntimeError, 'Installer command log'):
            self.m.verify_installer_evidence(self.work / 'matrix', identity)

    def test_installer_subset_old_source_or_unexecuted_flag_cannot_be_final_evidence(self):
        report, identity = self.installer_report()
        for delta in (dict(expected_cases=report['expected_cases'][:-1], cases=report['cases'][:-1]),
                      dict(source_revision='b' * 40), dict(powershell_executed=False), dict(input_immutable=False)):
            altered = dict(report, **delta)
            self.m.builder.write(self.work / 'matrix/results.json', altered)
            self.m.installer.seal_evidence(self.work / 'matrix')
            with self.subTest(delta=list(delta)), self.assertRaises(RuntimeError):
                self.m.verify_installer_evidence(self.work / 'matrix', identity)

    def test_complete_case_labels_without_executed_commands_are_rejected(self):
        report, identity = self.installer_report()
        report['commands'] = report['commands'][:-1]
        self.m.builder.write(self.work / 'matrix/results.json', report)
        self.m.installer.seal_evidence(self.work / 'matrix')
        with self.assertRaisesRegex(RuntimeError, 'case command'):
            self.m.verify_installer_evidence(self.work / 'matrix', identity)

    def test_relabelled_baseline_receipt_is_rejected(self):
        report, identity = self.installer_report()
        report['anr_update']['baseline_manifest_sha256'] = '0' * 64
        self.m.builder.write(self.work / 'matrix/results.json', report)
        self.m.installer.seal_evidence(self.work / 'matrix')
        with self.assertRaisesRegex(RuntimeError, 'pinned 2.3.1'):
            self.m.verify_installer_evidence(self.work / 'matrix', identity)


if __name__ == '__main__':
    unittest.main(verbosity=2)
