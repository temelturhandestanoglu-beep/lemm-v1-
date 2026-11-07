"""Bounded real Git/checkpoint fixtures, not a substitute for final full replay."""
from pathlib import Path
import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ENTRY = Path(os.environ.get('H024_ASSEMBLER', HERE/'assemble-current-checkpoint.py'))
HISTORICAL = 'a3125ac97f6ca1af797c755b472019d1129d2988'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def put(root, name, data):
    path = root/name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode())
    return path


def inventory(root):
    return {p.relative_to(root).as_posix(): digest(p.read_bytes())
            for p in root.rglob('*') if p.is_file() and not p.is_symlink()}


class CurrentAssembly(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='h024-assembly-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = self.root/'authenticated/H023 tree'
        self.base.mkdir(parents=True)
        self.git(self.base, 'init', '-q')
        self.git(self.base, 'config', 'user.email', 'fixture@example.invalid')
        self.git(self.base, 'config', 'user.name', 'Fixture')
        put(self.base, 'OptiScaler/a.cpp', 'honest H023\n')
        put(self.base, 'OptiScaler.ini', '[XeFG]\nXeFGFlipQueue=off\n')
        put(self.base, 'history.md', 'unchanged baseline\n')
        self.git(self.base, 'add', '.')
        for n in range(9):
            self.git(self.base, 'update-index', '--add', '--cacheinfo',
                     '160000', str(n+1)*40, 'external/sdk'+str(n))
        self.git(self.base, 'commit', '-qm', 'honest local H023')
        self.base_commit = self.git(self.base, 'rev-parse', 'HEAD').decode().strip()
        self.repo = self.root/'unrelated-layout/deep/final-source'
        self.git(self.root, 'clone', '-q', str(self.base), str(self.repo))
        self.git(self.repo, 'config', 'user.email', 'fixture@example.invalid')
        self.git(self.repo, 'config', 'user.name', 'Fixture')
        put(self.repo, 'OptiScaler/a.cpp', 'final cumulative bytes\n')
        put(self.repo, 'OptiScaler/fields.inc', 'SDR_FIELD(ColorStrength, 0.0f)\n')
        self.commit('final source')
        self.previous = self.root/'immutable-v25'
        for name in ['progress/H023-Daniel-Opti-XeFG/restore-source-h023.py',
                     'progress/H022-Daniel-OptiFG/restore-source-h022.py']:
            put(self.previous, name, (HERE/'test-fixtures/checkpoint'/name).read_bytes())
        overlay = self.previous/'progress/H024-Mega'
        put(overlay, 'source/OptiScaler/a.cpp', 'v25 bytes\n')
        snapshot = {'schema_version': 1, 'release': 'H024', 'parent_release': 'H023',
                    'base_commit': HISTORICAL, 'source_commit': 'c'*40,
                    'files': {'OptiScaler/a.cpp': {'before_sha256': digest(b'honest H023\n'),
                                                  'sha256': digest(b'v25 bytes\n')}}}
        put(overlay, 'evidence/source-snapshot.json', json.dumps(snapshot))
        put(overlay, 'sdd/progress.md', 'historical accepted ledger\n')
        put(overlay, 'recovery/pending-branches/old/source-snapshot.json', '{"historical":true}\n')
        put(self.previous, 'checkpoint-info.json', json.dumps({
            'version': 25, 'cumulative': True, 'environment_version': 39,
            'restoration_entry': 'progress/H024-Mega/restore-source-h024.py',
            'current_source_commit': 'c'*40, 'current_source_restore_verified': True,
            'current_source_restore_files': 999, 'release_ready': True,
            'source_overlay_order': ['H023 verified source snapshot', 'H024 old snapshot'],
            'work_in_progress': {'phase': 'obsolete phase', 'task5': 'obsolete task status',
                'runtime_dll_sha256': 'd'*64, 'pending_branch_snapshots': [{'name': 'old'}]}}))
        put(self.previous, 'preserved-history.txt', 'old evidence\n')
        self.environment = self.root/'physical environment'
        put(self.environment, 'input.txt', 'locked environment\n')
        put(overlay, 'environment-inputs.json', json.dumps({'environment_version': 39,
            'files': {'input.txt': digest(b'locked environment\n')}}))
        self.manifest()
        self.ledger = put(self.root, 'active-ledger.md', 'current continuation\n')
        self.evidence = self.root/'selected-evidence'
        put(self.evidence, 'result.json', '{"passed":true}\n')
        put(self.evidence, 'source.inc', 'source evidence\n')
        put(self.evidence, 'fixture/.GiT/metadata.h', 'must not escape\n')
        put(self.evidence, 'fixture/__pycache__/cache.py', 'must not escape\n')
        self.selection = put(self.root, 'evidence.json', json.dumps({'focused': str(self.evidence)}))
        self.output = self.root/'new-checkpoint'
        self.report = self.root/'assembly.json'

    def git(self, repo, *args):
        return subprocess.check_output(['git', '-C', str(repo), *args], stderr=subprocess.PIPE)

    def commit(self, message):
        self.git(self.repo, 'add', '-A')
        self.git(self.repo, 'commit', '-qm', message)
        self.head = self.git(self.repo, 'rev-parse', 'HEAD').decode().strip()

    def manifest(self):
        values = inventory(self.previous)
        put(self.previous, 'CHECKPOINT-MANIFEST.sha256', ''.join(
            value+'\t'+name+'\n' for name, value in sorted(values.items())
            if name != 'CHECKPOINT-MANIFEST.sha256'))

    def command(self):
        return [sys.executable, str(ENTRY), '--previous', str(self.previous),
                '--source-repo', str(self.repo), '--source-commit', self.head,
                '--base-repo', str(self.base), '--base-commit', self.base_commit,
                '--environment', str(self.environment), '--output', str(self.output),
                '--version', '26', '--ledger', str(self.ledger), '--evidence', str(self.selection),
                '--phase', 'final-source-awaiting-binary-validation',
                '--task-status', 'Reviewed source integrated; final gates pending',
                '--report', str(self.report)]

    def execute(self):
        return subprocess.run(self.command(), capture_output=True, text=True)

    def rejects(self, expected):
        before = inventory(self.previous)
        result = self.execute()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(expected, result.stderr)
        self.assertFalse(self.output.exists())
        self.assertFalse(self.report.exists())
        self.assertEqual(inventory(self.previous), before)

    def test_current_layout_exports_full_delta_preserves_history_and_pending_truth(self):
        before = inventory(self.previous)
        result = self.execute()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        self.assertEqual(inventory(self.previous), before)
        overlay = self.output/'progress/H024-Mega'
        snapshot = json.loads((overlay/'evidence/source-snapshot.json').read_text())
        self.assertEqual(set(snapshot['files']), {'OptiScaler/a.cpp', 'OptiScaler/fields.inc'})
        self.assertEqual(snapshot['files']['OptiScaler/a.cpp']['before_sha256'], digest(b'honest H023\n'))
        self.assertIsNone(snapshot['files']['OptiScaler/fields.inc']['before_sha256'])
        self.assertEqual(snapshot['base_commit'], HISTORICAL)
        self.assertEqual(snapshot['recovered_base_commit'], self.base_commit)
        self.assertEqual(snapshot['source_commit'], self.head)
        self.assertEqual((overlay/'source/OptiScaler/a.cpp').read_bytes(), b'final cumulative bytes\n')
        self.assertEqual((overlay/'sdd/progress.md').read_bytes(), b'historical accepted ledger\n')
        self.assertEqual((overlay/'continuation/active-ledger.md').read_bytes(), b'current continuation\n')
        self.assertTrue((overlay/'evidence/source-snapshot-v25.json').is_file())
        self.assertTrue((overlay/'recovery/pending-branches/old/source-snapshot.json').is_file())
        evidence = inventory(overlay/'continuation/evidence/focused')
        self.assertEqual(set(evidence), {'result.json', 'source.inc'})
        info = json.loads((self.output/'checkpoint-info.json').read_text())
        self.assertEqual(info['current_source_commit'], self.head)
        self.assertFalse(info['current_source_restore_verified'])
        self.assertFalse(info['release_ready'])
        self.assertFalse(info['game_gpu_verified'])
        self.assertNotIn('current_source_restore_files', info)
        self.assertEqual(info['work_in_progress']['phase'], 'final-source-awaiting-binary-validation')
        self.assertEqual(info['work_in_progress']['task5'], 'Reviewed source integrated; final gates pending')
        report = json.loads(self.report.read_text())
        self.assertEqual(len(report['source_gitlinks']), 9)
        self.assertTrue(report['real_restore_pending'])
        api = runpy.run_path(str(HERE/'restore-source-h024.py'))
        api['verified_parent'](self.output)
        api['verify_environment'](self.output, self.environment)

    def test_mixed_source_evidence_preserves_exact_bytes_and_provenance(self):
        expected = {
            'result.json': b'{"passed":true}\n',
            'source.inc': b'source evidence\n',
            'shaders/pass.hlsl': b'// shader\r\nfloat4 main() : SV_Target { return 1; }\r\n',
            'shaders/shared.hlsli': b'#define NR_SCALE 1.0\n',
            'src/probe.c': b'int probe(void) { return 1; }\n',
            'src/probe.cc': b'constexpr int value = 1;\n',
            'src/probe.cpp': b'#include "api.hpp"\r\n',
            'src/api.h': b'#pragma once\n',
            'src/api.hpp': b'#pragma once\r\n',
        }
        for name, data in expected.items():
            put(self.evidence, name, data)
        for name in ('fixture/.GiT/discard.hlsl', 'fixture/__pycache__/discard.hlsli',
                     'feature-audit/private/discard.hlsl', 'feature-audit/python/discard.hlsli',
                     'feature-audit/tools/discard.cc', 'download-inputs.json',
                     'h023-download.json', 'h023-download-result.json',
                     'payload.dll', 'payload.exe', 'payload.zip', 'weights.onnx', 'weights.bin'):
            put(self.evidence, name, b'excluded payload\n')
        protected = put(self.root, 'outside-source/protected.hlsl', b'outside source must stay outside\n')
        (self.evidence/'linked.hlsl').symlink_to(protected)
        (self.evidence/'linked-directory').symlink_to(protected.parent, target_is_directory=True)
        result = self.execute()
        self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        destination = self.output/'progress/H024-Mega/continuation/evidence/focused'
        self.assertEqual({p.relative_to(destination).as_posix(): p.read_bytes()
                          for p in destination.rglob('*') if p.is_file()}, expected)
        self.assertFalse(any(p.is_symlink() for p in destination.rglob('*')))
        expected_hashes = {name: digest(data) for name, data in expected.items()}
        report = json.loads(self.report.read_text())
        provenance = json.loads((self.output/'progress/H024-Mega/continuation/provenance.json').read_text())
        self.assertEqual(report['evidence']['focused']['files'], expected_hashes)
        self.assertEqual(provenance['evidence']['focused']['files'], expected_hashes)
        self.assertEqual(protected.read_bytes(), b'outside source must stay outside\n')

    def test_explicit_shader_source_files_preserve_exact_bytes_and_provenance(self):
        for index, suffix in enumerate(('.hlsl', '.hlsli', '.c', '.cc')):
            with self.subTest(suffix=suffix):
                data = b'// exact explicitly selected source\r\n'
                source = put(self.evidence, 'explicit'+suffix, data)
                self.selection.write_text(json.dumps({'focused': str(source)}))
                self.output = self.root/('checkpoint-'+str(index))
                self.report = self.root/('report-'+str(index)+'.json')
                result = self.execute()
                self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
                destination = self.output/'progress/H024-Mega/continuation/evidence/focused'/source.name
                self.assertEqual(destination.read_bytes(), data)
                report = json.loads(self.report.read_text())
                self.assertEqual(report['evidence']['focused']['files'], {source.name: digest(data)})

    def test_untrusted_parent_never_imports_even_when_its_manifest_is_self_consistent(self):
        marker = self.root/'unverified-executed'
        put(self.previous, 'progress/H023-Daniel-Opti-XeFG/restore-source-h023.py',
            'from pathlib import Path\nPath('+repr(str(marker))+').write_text("executed")\n')
        self.manifest()
        self.rejects('Historical restore helper changed')
        self.assertFalse(marker.exists())

    def test_deletion_is_rejected_without_partial_checkpoint(self):
        (self.repo/'history.md').unlink()
        self.commit('unsupported deletion')
        self.rejects('Unsupported cumulative source delta')

    def test_changed_gitlink_is_rejected_without_partial_checkpoint(self):
        self.git(self.repo, 'update-index', '--cacheinfo', '160000', 'f'*40, 'external/sdk0')
        self.git(self.repo, 'commit', '-qm', 'unsupported SDK change')
        self.head = self.git(self.repo, 'rev-parse', 'HEAD').decode().strip()
        self.rejects('SDK gitlinks changed')

    def test_changed_environment_is_not_relocked(self):
        put(self.environment, 'input.txt', 'different input\n')
        self.rejects('Environment input changed')

    def test_binary_delta_is_rejected_by_existing_source_policy(self):
        put(self.repo, 'models/weights.bin', b'not source')
        self.commit('unsupported model payload')
        self.rejects('Non-source payload')

    def test_frozen_head_and_clean_source_are_required(self):
        actual = self.head
        self.head = self.base_commit
        self.rejects('Final HEAD does not match')
        self.head = actual
        put(self.repo, 'OptiScaler/a.cpp', 'dirty source\n')
        self.rejects('Source checkout is modified')

    def test_report_cannot_mutate_declared_evidence(self):
        self.report = self.evidence/'assembly.json'
        self.rejects('Report overlaps an input')

    def test_report_cannot_contain_checkpoint_output(self):
        self.report = self.root/'new-artifacts'
        self.output = self.report/'checkpoint'
        self.rejects('Report and checkpoint outputs overlap')

    def test_evidence_labels_cannot_alias_the_destination_root(self):
        self.selection.write_text(json.dumps({'.': str(self.evidence)}))
        self.rejects('Evidence label must be one path component')

    def test_existing_output_is_preserved(self):
        put(self.output, 'existing.txt', 'do not replace\n')
        result = self.execute()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Output must be new', result.stderr)
        self.assertEqual((self.output/'existing.txt').read_bytes(), b'do not replace\n')


if __name__ == '__main__':
    unittest.main()
