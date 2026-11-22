"""Exercises the source ZIP contract with real Git repositories and blobs."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


HERE = Path(__file__).resolve().parent
ARCHIVER = HERE / 'source_archive.py'
PREFIX = 'Lemmylevni-2.2.0-candidate.3-Kaynak'


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args]).decode().strip()


def call(*args):
    return subprocess.run([sys.executable, '-B', *map(str, args)], capture_output=True, text=True)


def identity_module():
    path = HERE.parents[0] / 'h025/rebuild/source_identity.py'
    spec = importlib.util.spec_from_file_location('source_identity', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SourceArchiveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        git(self.repo, 'init', '-q')
        git(self.repo, 'config', 'core.autocrlf', 'false')
        (self.repo / '.gitattributes').write_bytes(b'omit.txt export-ignore\ntemplate.txt export-subst\n')
        (self.repo / 'omit.txt').write_bytes(b'committed and available\n')
        (self.repo / 'template.txt').write_bytes(b'$Format:%H$\n')
        (self.repo / 'binary.bin').write_bytes(b'\x00\xff\xaa\x01')
        self.header = self.repo / 'OptiScaler/resource.h'
        self.header.parent.mkdir()
        self.header.write_text('#define VER_FORK_VERSION "2.1.0"\n')
        self.first = self.commit('Initial source')
        self.header.write_text('#define VER_FORK_VERSION "2.2.0"\n#define VER_FORK_RELEASE_BUILD "candidate.3"\n')
        (self.repo / 'run.py').write_bytes(b'print("readable source")\n')
        git(self.repo, 'add', 'run.py')
        git(self.repo, 'update-index', '--chmod=+x', 'run.py')
        os.chmod(self.repo / 'run.py', 0o755)
        self.revision = self.commit('Current recovery source')
        git(self.repo, 'remote', 'add', 'private', 'https://example.invalid/private.git')
        self.archive = self.root / 'source.zip'

    def commit(self, message):
        git(self.repo, 'add', '-A')
        git(self.repo, '-c', 'user.name=Source Test', '-c', 'user.email=source@example.invalid',
            '-c', 'commit.gpgSign=false', '-c', f'core.hooksPath={self.root / "empty-hooks"}',
            'commit', '-q', '-m', message)
        return git(self.repo, 'rev-parse', 'HEAD')

    def produce(self, *, revision=None, output=None, repo=None):
        return call(ARCHIVER, '--repo', repo or self.repo, '--revision', revision or self.revision,
                    '--out', output or self.archive)

    def unpack(self):
        output = self.root / 'unpacked'
        with zipfile.ZipFile(self.archive) as archive:
            self.assertIsNone(archive.testzip())
            archive.extractall(output)
        return output / PREFIX

    def test_exact_tracked_bytes_and_standalone_history_round_trip(self):
        result = self.produce()
        self.assertEqual(result.returncode, 0, result.stderr)
        output = self.unpack()
        source = output / 'source'
        identity = identity_module()
        expected = identity.source_snapshot(self.repo)
        self.assertEqual(identity.source_snapshot(source), expected)
        metadata = json.loads((output / 'SOURCE-IDENTITY.json').read_bytes())
        self.assertEqual((metadata['product_version'], metadata['release_build']), ('2.2.0', 'candidate.3'))
        self.assertEqual(metadata['snapshot_digest'], identity.snapshot_digest(expected))
        self.assertEqual(metadata['source_file_count'], len(expected['files']))
        self.assertEqual((source / 'template.txt').read_bytes(), b'$Format:%H$\n')
        self.assertEqual((source / 'omit.txt').read_bytes(), b'committed and available\n')
        with zipfile.ZipFile(self.archive) as archive:
            mode = archive.getinfo(f'{PREFIX}/source/run.py').external_attr >> 16
            self.assertEqual(mode & 0o777, 0o755)
        restored = self.root / 'restored'
        result = call(output / 'restore.py', '--out', restored)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(git(restored, 'rev-parse', 'HEAD'), self.revision)
        self.assertEqual(git(restored, 'log', '--format=%H'), self.revision + '\n' + self.first)
        self.assertEqual(git(restored, 'remote'), '')
        self.assertEqual(identity.source_snapshot(restored), expected)
        self.assertEqual(git(restored, 'status', '--porcelain'), '')

    def test_historical_head_cannot_produce_candidate_archive(self):
        git(self.repo, 'checkout', '--detach', self.first)
        result = self.produce(revision=self.first)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('exactly 2.2.0', result.stderr)
        self.assertFalse(self.archive.exists())

    def test_archive_reproducible_after_git_repack(self):
        result = self.produce()
        self.assertEqual(result.returncode, 0, result.stderr)
        git(self.repo, 'repack', '-ad')
        second = self.root / 'source-again.zip'
        result = self.produce(output=second)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.archive.read_bytes(), second.read_bytes())

    def test_dirty_or_wrong_revision_leaves_no_output(self):
        result = self.produce(revision=self.first)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('HEAD', result.stderr)
        path = self.repo / 'binary.bin'
        path.write_bytes(b'\xfe\xff\xaa\x01')
        result = self.produce()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('clean', result.stderr)
        self.assertFalse(self.archive.exists())

    def test_existing_output_is_preserved(self):
        self.archive.write_bytes(b'existing archive')
        result = self.produce()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.archive.read_bytes(), b'existing archive')

    @unittest.skipIf(os.name == 'nt', 'case-sensitive test fixture requires a case-sensitive filesystem')
    def test_case_collision_is_rejected(self):
        for directory in ['Code', 'code']:
            target = self.repo / directory
            target.mkdir()
            (target / f'{directory}.txt').write_bytes(b'x')
        revision = self.commit('Case collision')
        result = self.produce(revision=revision)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('collision', result.stderr)
        self.assertFalse(self.archive.exists())

    @unittest.skipIf(os.name == 'nt', 'link and backslash paths are POSIX fixture cases')
    def test_link_and_unsafe_portable_path_are_rejected(self):
        alias = self.repo / 'alias'
        alias.symlink_to('binary.bin')
        revision = self.commit('Tracked link')
        result = self.produce(revision=revision)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Unsupported', result.stderr)
        alias.unlink()
        (self.repo / 'bad\\name').write_bytes(b'x')
        revision = self.commit('Unsafe Windows path')
        result = self.produce(revision=revision)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('portable source path', result.stderr)
        self.assertFalse(self.archive.exists())

    def test_restore_rejects_modified_source_bytes(self):
        result = self.produce()
        self.assertEqual(result.returncode, 0, result.stderr)
        output = self.unpack()
        (output / 'source/binary.bin').write_bytes(b'\xfe\xff\xaa\x01')
        restored = self.root / 'restored'
        result = call(output / 'restore.py', '--out', restored)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('binary.bin', result.stderr)
        self.assertFalse(restored.exists())


if __name__ == '__main__':
    unittest.main()
