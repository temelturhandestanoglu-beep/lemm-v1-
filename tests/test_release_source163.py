#!/usr/bin/env python3
"""Reject relabelled, modified and shadowed source before a release build."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('release_source163', ROOT / 'packaging/h025/rebuild/source_identity.py')
source = importlib.util.module_from_spec(spec); spec.loader.exec_module(source)

class ReleaseVersion(unittest.TestCase):
    def test_source_header_and_release_builder_share_163_version(self):
        builder_path = ROOT / 'packaging/v163/build.py'
        self.assertTrue(builder_path.is_file(), '1.6.3 release builder is missing')
        spec = importlib.util.spec_from_file_location('release163_version_test', builder_path)
        builder = importlib.util.module_from_spec(spec); spec.loader.exec_module(builder)
        self.assertEqual(builder.release_version(), '1.6.3')
        self.assertEqual(builder.VERSION, '1.6.3')
        self.assertEqual(builder.BASE_VERSION, '1.6.2')

class Identity(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        (self.repo / 'OptiScaler').mkdir()
        (self.repo / 'OptiScaler/main.cpp').write_text('int main() {return 0;}\n')
        subprocess.run(['git', 'init', '-q', str(self.repo)], check=True)
        self.git('add', 'OptiScaler/main.cpp')
        self.git('-c', 'user.name=fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'source')
    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args], text=True).strip()
    def test_exact_bytes(self):
        snap = source.source_snapshot(self.repo)
        self.assertEqual(snap['revision'], self.git('rev-parse', 'HEAD'))
        self.assertEqual(len(snap['files']), 1)
        self.assertEqual(source.snapshot_digest(snap), source.snapshot_digest(source.source_snapshot(self.repo)))
    def test_modified_file(self):
        (self.repo / 'OptiScaler/main.cpp').write_text('changed')
        with self.assertRaisesRegex(RuntimeError, 'differs'): source.source_snapshot(self.repo)
    def test_missing_file(self):
        (self.repo / 'OptiScaler/main.cpp').unlink()
        with self.assertRaisesRegex(RuntimeError, 'absent'): source.source_snapshot(self.repo)
    def test_shadow_include_even_if_ignored(self):
        (self.repo / '.git/info/exclude').write_text('OptiScaler/extra.h\n')
        (self.repo / 'OptiScaler/extra.h').write_text('#define changed 1\n')
        with self.assertRaisesRegex(RuntimeError, 'Uncommitted build input'): source.source_snapshot(self.repo)
    def test_symlinked_input(self):
        path = self.repo / 'OptiScaler/main.cpp'; path.unlink()
        replacement = self.repo / 'replacement'; replacement.write_text('int main() {return 0;}\n')
        path.symlink_to(replacement)
        with self.assertRaisesRegex(RuntimeError, 'Unsupported'): source.source_snapshot(self.repo)
    def test_portable_archive(self):
        snap = source.source_snapshot(self.repo); target = self.repo / 'portable'; target.mkdir()
        (target / 'OptiScaler').mkdir()
        data = (self.repo / 'OptiScaler/main.cpp').read_bytes()
        (target / 'OptiScaler/main.cpp').write_bytes(data)
        (target / 'SOURCE_REVISION.txt').write_text(snap['revision'])
        (target / 'SOURCE-SHA256.json').write_text(json.dumps(dict(schema=1, revision=snap['revision'], files=[
            dict(path='OptiScaler/main.cpp', bytes=len(data), sha256=snap['files']['OptiScaler/main.cpp'])])))
        self.assertEqual(source.source_snapshot(target), snap)
        (target / 'SOURCE_REVISION.txt').write_text('1' * 40)
        with self.assertRaisesRegex(RuntimeError, 'identity mismatch'): source.source_snapshot(target)

if __name__ == '__main__': unittest.main()
