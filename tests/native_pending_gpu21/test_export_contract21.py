"""Test the recovered exporter and manifest verifier without a Windows runtime."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import prepare
from verify import verify_manifest


HERE = Path(__file__).resolve().parent
PRODUCTION = (
    'OptiScaler/dlssnr/amd/PresentExperimental.h',
    'OptiScaler/telemetry/FrameProvenance.h',
)
FIXTURES = ('README.md', 'prepare.py', 'probe.cpp', 'test_oracle.py', 'verify.py')
METHODS = ('WaitForPost', 'WaitForFrame', 'TimedOut', 'Resume', 'ReleaseBackBuffer')


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args])


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def export(repo, revision, output, script=HERE / 'prepare.py'):
    return subprocess.run(
        [sys.executable, '-B', str(script), '--repo', str(repo),
         '--revision', revision, '--out', str(output)],
        text=True, capture_output=True, check=False,
    )


class ExportContractTests(unittest.TestCase):
    repository = HERE.parents[1]
    revision = None

    @classmethod
    def setUpClass(cls):
        cls.revision = cls.revision or git(cls.repository, 'rev-parse', 'HEAD').decode().strip()
        workspace = tempfile.TemporaryDirectory(prefix='lemmylevni-export-')
        cls.addClassCleanup(workspace.cleanup)
        cls.scratch = Path(workspace.name)
        cls.output = cls.scratch / 'complete'
        result = export(cls.repository, cls.revision, cls.output)
        if result.returncode:
            raise AssertionError(result.stderr)

    def setUp(self):
        workspace = tempfile.TemporaryDirectory(dir=self.scratch)
        self.addCleanup(workspace.cleanup)
        self.case_dir = Path(workspace.name)

    def test_production_ranges_and_file_identities(self):
        manifest_path = self.output / 'source-manifest.json'
        manifest, manifest_sha = verify_manifest(manifest_path)
        self.assertEqual(manifest_sha, sha256(manifest_path.read_bytes()))
        self.assertEqual(manifest['revision'], self.revision)
        tree = git(self.repository, 'rev-parse', f'{self.revision}^{{tree}}').decode().strip()
        self.assertEqual(manifest['tree'], tree)
        sources = {}
        for path in PRODUCTION:
            with self.subTest(path=path):
                blob = git(self.repository, 'rev-parse', f'{self.revision}:{path}').decode().strip()
                raw = git(self.repository, 'cat-file', 'blob', blob)
                self.assertEqual(manifest['sources'][path], {
                    'blob': blob, 'sha256': sha256(raw), 'bytes': len(raw),
                })
                self.assertEqual((self.output / 'production' / Path(path).name).read_bytes(), raw)
                sources[path] = raw
        self.assertEqual([row['name'] for row in manifest['ranges']], list(METHODS))
        sections = []
        for row in manifest['ranges']:
            source = sources[row['source']]
            start, end = row['start'], row['end_exclusive']
            body = source[start:end]
            self.assertTrue(body.startswith(row['marker'].encode()))
            self.assertTrue(body.endswith(b'}'))
            self.assertEqual(row['sha256'], sha256(body))
            self.assertEqual(row['first_line'], source[:start].count(b'\n') + 1)
            self.assertEqual(row['last_line'], source[:end].count(b'\n') + 1)
            sections.append(body)
        self.assertEqual((self.output / 'production_methods.inl').read_bytes(), b'\n\n'.join(sections) + b'\n')
        self.assertEqual(set(manifest['files']), set(FIXTURES) | {
            'build_identity.h', 'production_methods.inl',
            'production/PresentExperimental.h', 'production/FrameProvenance.h',
        })
        for name in FIXTURES:
            self.assertEqual((self.output / name).read_bytes(), (HERE / name).read_bytes())

    def test_rejects_short_and_unknown_revisions(self):
        for revision in [self.revision[:12], '0' * 40]:
            with self.subTest(revision=revision):
                output = self.case_dir / revision
                result = export(self.repository, revision, output)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(output.exists())

    def test_rejects_worktree_content_different_from_pinned_sources(self):
        repo = self.case_dir / 'repo'
        repo.mkdir()
        git(repo, 'init', '-q')
        git(repo, 'config', 'core.autocrlf', 'false')
        for path in PRODUCTION:
            copy = repo / path
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(git(self.repository, 'show', f'{self.revision}:{path}'))
        git(repo, 'add', '--', *PRODUCTION)
        empty_hooks = self.case_dir / 'empty-hooks'
        empty_hooks.mkdir()
        git(repo, '-c', 'user.name=Exporter Test', '-c', 'user.email=exporter@example.invalid',
            '-c', 'commit.gpgSign=false', '-c', f'core.hooksPath={empty_hooks}',
            'commit', '--quiet', '-m', 'Copy exact production inputs for worktree tests')
        revision = git(repo, 'rev-parse', 'HEAD').decode().strip()
        for path in PRODUCTION:
            with self.subTest(path=path):
                source = repo / path
                original = source.read_bytes()
                source.write_bytes(original + b'\n// Local change\n')
                output = self.case_dir / source.name
                result = export(repo, revision, output)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f'working source differs from pinned commit: {path}', result.stderr)
                self.assertFalse(output.exists())
                source.write_bytes(original)

    def test_extractor_rejects_ambiguous_marker_and_unclosed_raw_delimiter(self):
        marker = b'bool WaitForPost('
        complete = b'bool WaitForPost() { /* } */ auto text = R"tag(})tag"; return true; }'
        self.assertEqual(prepare.extract(complete + b' next', marker), (0, len(complete)))
        with self.assertRaisesRegex(ValueError, 'missing or ambiguous function marker'):
            prepare.extract(complete * 2, marker)
        bad = complete.replace(b')tag"', b')other"')
        with self.assertRaisesRegex(ValueError, 'unterminated raw string'):
            prepare.extract(bad, marker)

    def test_missing_fixture_rejected_before_writing(self):
        incomplete = self.case_dir / 'fixtures'
        incomplete.mkdir()
        for name in FIXTURES:
            if name != 'probe.cpp':
                shutil.copyfile(HERE / name, incomplete / name)
        output = self.case_dir / 'failed'
        result = export(self.repository, self.revision, output, incomplete / 'prepare.py')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('missing probe fixture: probe.cpp', result.stderr)
        self.assertFalse(output.exists())

    def test_verifier_rejects_changed_fixture_and_displaced_range(self):
        output = self.case_dir / 'tampered'
        shutil.copytree(self.output, output)
        fixture = output / 'probe.cpp'
        original = fixture.read_bytes()
        fixture.write_bytes(original + b'\n// Changed after export\n')
        manifest_path = output / 'source-manifest.json'
        with self.assertRaisesRegex(ValueError, 'input changed: probe.cpp'):
            verify_manifest(manifest_path)
        fixture.write_bytes(original)
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        manifest['ranges'][0]['start'] += 1
        manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'production range mismatch'):
            verify_manifest(manifest_path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=HERE.parents[1])
    parser.add_argument('--revision')
    args, unittest_args = parser.parse_known_args()
    ExportContractTests.repository = args.repo.resolve()
    ExportContractTests.revision = args.revision
    unittest.main(argv=[sys.argv[0], *unittest_args])
