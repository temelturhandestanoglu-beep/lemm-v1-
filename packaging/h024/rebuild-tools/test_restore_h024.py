"""H024 restoration behavior on disposable files; no graphics or vendor execution."""
from pathlib import Path
import hashlib
import json
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('restore-source-h024.py')
BASE = 'a3125ac97f6ca1af797c755b472019d1129d2988'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def put(root, name, data):
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode())
    return p

def inventory(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob('*') if p.is_file()}

class Restore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='h024-restore-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo, self.overlay = self.root/'repo', self.root/'overlay'
        put(self.repo, 'OptiScaler.ini', '[XeFG]\nXeFGFlipQueue=off\n')
        put(self.repo, 'OptiScaler/a.cpp', 'old a\n')
        put(self.repo, 'OptiScaler/b.cpp', 'old b\n')
        put(self.repo, 'unrelated.txt', 'keep\n')
        self.record = {'schema_version': 1, 'release': 'H024', 'parent_release': 'H023',
                       'base_commit': BASE, 'source_commit': 'c'*40, 'files': {}}
        for name, old, new in [('OptiScaler/a.cpp', b'old a\n', b'new a\n'),
                               ('OptiScaler/b.cpp', b'old b\n', b'new b\n'),
                               ('tests/new.cpp', None, b'new test\n')]:
            put(self.overlay/'source', name, new)
            self.record['files'][name] = {'before_sha256': digest(old) if old else None,
                                         'sha256': digest(new)}
        self.save()

    def save(self):
        put(self.overlay, 'evidence/source-snapshot.json', json.dumps(self.record))

    def api(self):
        self.assertTrue(SCRIPT.is_file(), 'H024 restorer implementation is missing')
        return runpy.run_path(str(SCRIPT))

    def apply(self):
        return self.api()['apply_overlay'](self.overlay, self.repo)

    def refuses_without_write(self, reason=None):
        before = inventory(self.repo)
        with self.assertRaises((ValueError, OSError)) as refusal:
            self.apply()
        self.assertEqual(inventory(self.repo), before)
        if reason is not None:
            self.assertEqual(str(refusal.exception), reason)

    def test_apply_replay_and_unrelated_bytes(self):
        result = self.apply()
        self.assertEqual(result['changed_files'], 3)
        self.assertEqual((self.repo/'OptiScaler/a.cpp').read_bytes(), b'new a\n')
        self.assertEqual((self.repo/'tests/new.cpp').read_bytes(), b'new test\n')
        self.assertEqual((self.repo/'unrelated.txt').read_bytes(), b'keep\n')
        before = inventory(self.repo)
        self.assertEqual(self.apply()['changed_files'], 0)
        self.assertEqual(inventory(self.repo), before)

    def test_cpp_include_fragment_restores_exact_bytes(self):
        name = 'OptiScaler/dlssnr/backend/NeuralHub09SdrEffectsFields.inc'
        data = b'SDR_FIELD(ColorStrength, 0.0f)\n'
        put(self.overlay/'source', name, data)
        self.record['files'][name] = {'before_sha256': None, 'sha256': digest(data)}
        self.save()
        self.assertEqual(self.apply()['changed_files'], 4)
        self.assertEqual((self.repo/name).read_bytes(), data)
        self.assertEqual(self.apply()['changed_files'], 0)

    def test_late_unknown_input_cannot_partially_overwrite(self):
        put(self.repo, 'OptiScaler/b.cpp', 'user changed\n')
        self.refuses_without_write()

    def test_corrupt_payload_is_rejected_before_write(self):
        put(self.overlay/'source', 'tests/new.cpp', 'corrupt\n')
        self.refuses_without_write()

    def test_undeclared_payload_is_rejected(self):
        put(self.overlay/'source', 'tests/hidden.cpp', 'extra\n')
        self.refuses_without_write()

    def test_missing_payload_is_rejected(self):
        (self.overlay/'source/tests/new.cpp').unlink()
        self.refuses_without_write()

    def test_unknown_new_file_is_preserved(self):
        put(self.repo, 'tests/new.cpp', 'user test\n')
        self.refuses_without_write()

    def test_existing_directory_is_not_replaced(self):
        (self.repo/'tests/new.cpp').mkdir(parents=True)
        self.refuses_without_write()

    def test_unsafe_source_paths(self):
        for name in ['../escape.cpp', '/absolute.cpp', 'C:/absolute.cpp', 'tests\\bad.cpp',
                     '.git/config', 'tests/../bad.cpp', 'tests//bad.cpp', 'tests/a\tb.cpp']:
            with self.subTest(path=name):
                self.record['files'][name] = {'before_sha256': None, 'sha256': digest(b'x')}
                self.save()
                self.refuses_without_write()
                del self.record['files'][name]

    def test_case_collision(self):
        self.record['files']['optiscaler/A.cpp'] = self.record['files']['OptiScaler/a.cpp']
        self.save()
        self.refuses_without_write()

    def test_non_source_and_model_payloads(self):
        for name in ['OptiScaler/x.dll', 'tests/x.bin', 'models/x.h', 'weights/x.json',
                     'models/x.inc', 'weights/x.inc',
                     'tests/x.zip', 'tests/x.onnx', 'tests/x.pth', 'tests/x.pyc']:
            with self.subTest(path=name):
                data = b'x\n'
                payload = put(self.overlay/'source', name, data)
                self.record['files'][name] = {'before_sha256': None, 'sha256': digest(data)}
                try:
                    self.save()
                    self.refuses_without_write('Non-source payload: ' + name)
                finally:
                    payload.unlink()
                    if not any(payload.parent.iterdir()):
                        payload.parent.rmdir()
                    del self.record['files'][name]
                    self.save()

    def test_required_metadata_and_base(self):
        for key, bad in [('schema_version', 2), ('release', 'H023'), ('parent_release', 'H022'),
                         ('base_commit', 'b'*40), ('source_commit', 'not-a-commit')]:
            with self.subTest(key=key):
                old = self.record[key]
                self.record[key] = bad
                self.save()
                self.refuses_without_write()
                self.record[key] = old

    def test_absent_required_metadata(self):
        for key in ['release', 'parent_release', 'base_commit', 'source_commit']:
            with self.subTest(key=key):
                old = self.record.pop(key)
                self.save()
                self.refuses_without_write()
                self.record[key] = old

    def test_invalid_hashes(self):
        row = self.record['files']['OptiScaler/a.cpp']
        for key in ['before_sha256', 'sha256']:
            old = row[key]
            row[key] = 'invalid'
            self.save()
            self.refuses_without_write()
            row[key] = old

    def test_symlinked_target_parent_is_refused(self):
        outside = self.root/'outside'
        outside.mkdir()
        (self.repo/'tests').symlink_to(outside, target_is_directory=True)
        self.refuses_without_write()
        self.assertFalse((outside/'new.cpp').exists())

    def test_symlinked_repository_root_is_refused(self):
        link = self.root/'linked-repo'
        link.symlink_to(self.repo, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.api()['apply_overlay'](self.overlay, link)

    def test_symlinked_overlay_is_refused(self):
        link = self.root/'linked-overlay'
        link.symlink_to(self.overlay, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.api()['apply_overlay'](link, self.repo)

    def test_preference_is_required_and_preserved(self):
        put(self.repo, 'OptiScaler.ini', '[XeFG]\nXeFGFlipQueue=on\n')
        self.refuses_without_write()

    def test_overlay_cannot_reenable_flip_queue(self):
        name = 'OptiScaler.ini'
        data = b'[XeFG]\nXeFGFlipQueue=on\n'
        self.record['files'][name] = {'before_sha256': digest((self.repo/name).read_bytes()),
                                     'sha256': digest(data)}
        put(self.overlay/'source', name, data)
        self.save()
        self.refuses_without_write()

    def test_duplicate_json_key_is_rejected(self):
        p = self.overlay/'evidence/source-snapshot.json'
        p.write_text(p.read_text().replace('"release": "H024"', '"release":"H024","release":"H024"'))
        self.refuses_without_write()

    def checkpoint_fixture(self):
        c = self.root/'checkpoint'
        source = SCRIPT.parent/'test-fixtures/checkpoint'
        for name in ['progress/H023-Daniel-Opti-XeFG/restore-source-h023.py',
                     'progress/H022-Daniel-OptiFG/restore-source-h022.py']:
            put(c, name, (source/name).read_bytes())
        shutil.copytree(self.overlay, c/'progress/H024-Mega')
        put(c, 'checkpoint-info.json', json.dumps({'cumulative': True, 'environment_version': 39,
            'restoration_entry': 'progress/H024-Mega/restore-source-h024.py'}))
        put(c, 'preserved-history.txt', 'history\n')
        put(self.root/'environment', 'input.txt', 'locked environment\n')
        put(c, 'progress/H024-Mega/environment-inputs.json', json.dumps({'environment_version': 39,
            'files': {'input.txt': digest(b'locked environment\n')}}))
        self.checkpoint_manifest(c)
        return c

    def checkpoint_manifest(self, checkpoint):
        files = inventory(checkpoint)
        put(checkpoint, 'CHECKPOINT-MANIFEST.sha256', ''.join(digest(data)+'\t'+name+'\n'
            for name, data in sorted(files.items()) if name != 'CHECKPOINT-MANIFEST.sha256'))

    def test_pinned_parent_and_complete_checkpoint_verify_without_execution(self):
        c = self.checkpoint_fixture()
        parent = self.api()['verified_parent'](c)
        self.assertTrue(callable(parent['apply_overlay']))
        self.assertFalse((self.root/'source').exists())

    def test_modified_historical_script_cannot_execute(self):
        c = self.checkpoint_fixture()
        marker = self.root/'executed'
        put(c, 'progress/H022-Daniel-OptiFG/restore-source-h022.py',
            'from pathlib import Path\nPath('+repr(str(marker))+').write_text("executed")\n')
        self.checkpoint_manifest(c)
        with self.assertRaises(ValueError):
            self.api()['verified_parent'](c)
        self.assertFalse(marker.exists())

    def test_assembler_authenticates_parent_before_import(self):
        c = self.checkpoint_fixture()
        marker = self.root/'unverified-import-executed'
        put(c, 'progress/H023-Daniel-Opti-XeFG/restore-source-h023.py',
            'from pathlib import Path\nPath('+repr(str(marker))+').write_text("executed")\n'
            'raise RuntimeError("unverified import executed")\n')
        self.checkpoint_manifest(c)
        # The current helper is trusted tooling, separate from the predecessor.
        put(self.root, 'checkpoint-tools/restore-source-h024.py', SCRIPT.read_bytes())
        output = self.root/'assembled-checkpoint'
        result = subprocess.run([sys.executable,
            str(SCRIPT.with_name('assemble-recovery-checkpoint.py')),
            '--workspace', str(self.root), '--previous', str(c),
            '--output', str(output), '--version', '999'], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(marker.exists(), 'Unverified predecessor code executed')
        self.assertFalse(output.exists(), 'Rejected predecessor created a checkpoint')
        self.assertIn('Historical restore helper changed', result.stderr)

    def test_checkpoint_evidence_omits_nested_vcs_fixture_metadata(self):
        source, target = self.root/'fixture-evidence', self.root/'copied-evidence'
        put(source, 'fixture/.git/ignored.h', 'disposable VCS fixture\n')
        put(source, 'second/.GiT/ignored.py', 'case variant VCS fixture\n')
        put(source, 'case/source.inc', 'SDR_FIELD(ColorStrength, 0.0f)\n')
        put(source, 'case/result.json', '{"passed":true}\n')
        assembler = runpy.run_path(str(SCRIPT.with_name('assemble-recovery-checkpoint.py')))
        assembler['copy_text'](source, target)
        self.assertEqual(inventory(target), {
            'case/source.inc': b'SDR_FIELD(ColorStrength, 0.0f)\n',
            'case/result.json': b'{"passed":true}\n'})
        self.assertEqual(set(self.api()['regular_files'](target)),
                         {'case/source.inc', 'case/result.json'})

    def test_unrelated_checkpoint_corruption_is_rejected(self):
        c = self.checkpoint_fixture()
        put(c, 'preserved-history.txt', 'tampered history\n')
        with self.assertRaises(ValueError):
            self.api()['verified_parent'](c)
        self.assertFalse((self.root/'source').exists())

    def test_wrong_checkpoint_entry_is_rejected(self):
        c = self.checkpoint_fixture()
        put(c, 'checkpoint-info.json', json.dumps({'cumulative': True, 'environment_version': 39,
            'restoration_entry': 'progress/H023-Daniel-Opti-XeFG/restore-source-h023.py'}))
        self.checkpoint_manifest(c)
        with self.assertRaises(ValueError):
            self.api()['verified_parent'](c)

    def test_changed_environment_does_not_start_parent(self):
        self.checkpoint_fixture()
        put(self.root/'environment', 'input.txt', 'changed\n')
        with self.assertRaises(ValueError):
            self.api()['restore_workspace'](self.root)
        self.assertFalse((self.root/'source').exists())

    def test_linked_environment_does_not_start_parent(self):
        self.checkpoint_fixture()
        env = self.root/'environment'
        env.rename(self.root/'environment-real')
        env.symlink_to(self.root/'environment-real', target_is_directory=True)
        with self.assertRaises(ValueError):
            self.api()['restore_workspace'](self.root)
        self.assertFalse((self.root/'source').exists())

    def test_bad_archive_does_not_start_parent(self):
        self.checkpoint_fixture()
        put(self.root, 'opennr-base.tar.gz', b'invalid archive')
        with self.assertRaises(ValueError):
            self.api()['restore_workspace'](self.root)
        self.assertFalse((self.root/'source').exists())

if __name__ == '__main__':
    unittest.main(verbosity=2)
