"""Small real-Git fixtures for the 1.02 recovery helper."""
import base64
import concurrent.futures
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
CONTROL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CONTROL))
import apply_delta
import common


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.repo = self.root / 'source'
        self.control = self.root / 'control'
        self.parts = self.control / 'parts'
        self.parts.mkdir(parents=True)
        self.repo.mkdir()
        self.git('init', '-q')
        self.git('config', 'user.name', 'Recovery fixture')
        self.git('config', 'user.email', 'fixture@localhost')
        for contents in ('ancestor', 'previous', 'target'):
            (self.repo / 'version').write_text(contents)
            self.git('add', 'version')
            self.git('commit', '-qm', contents)
            setattr(self, contents, common.source_identity(self.repo))
        bundle = self.root / 'target-1.02-after-v100.bundle'
        self.git('bundle', 'create', str(bundle), 'HEAD', '^' + self.previous['revision'])
        data = bundle.read_bytes()
        encoded = base64.b64encode(data)
        self.part = self.parts / 'part-000.b64'
        self.part.write_bytes(encoded)
        identity = lambda block: dict(bytes=len(block), sha256=common.sha(block))
        delta = dict(name=bundle.name, ref='HEAD', parts=[dict(path=self.part.name,
                     encoded=identity(encoded), decoded=identity(data))], **identity(data))
        self.spec = dict(schema=1, finalized=True, product_version='1.02',
                         previous_product=self.previous, product=self.target, delta=delta)
        self.write_spec()
        self.git('checkout', '-q', '-B', 'retained-previous', self.previous['revision'])

    def git(self, *args):
        return subprocess.check_output(['git', '-C', str(self.repo), *args], text=True).strip()

    def write_spec(self):
        (self.control / 'source.json').write_text(json.dumps(self.spec))

    def recover(self, receipt=None):
        args = ['apply_delta.py', '--repo', str(self.repo)]
        if receipt is not None:
            args += ['--receipt', str(receipt)]
        with patch.object(apply_delta, '__file__', str(self.control / 'apply_delta.py')), \
             patch.object(sys, 'argv', args), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(apply_delta.main(), 0)

    def test_real_bundle_and_repeat(self):
        initial = self.root / 'new' / 'initial.json'
        self.recover(initial)
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.target['revision'])
        self.assertEqual(self.git('rev-parse', 'retained-previous'), self.previous['revision'])
        self.assertEqual(self.git('status', '--porcelain'), '')
        self.assertEqual(json.loads(initial.read_text())['source'], self.target)
        second = self.root / 'second.json'
        self.recover(second)
        self.assertEqual(initial.read_bytes(), second.read_bytes())

    def test_corrupt_bundle_on_both_paths(self):
        self.part.write_bytes(b'corrupt')
        for revision in (self.previous, self.target):
            self.git('checkout', '-q', '--detach', revision['revision'])
            with self.assertRaisesRegex(ValueError, 'Byte identity'):
                self.recover()
            self.assertEqual(self.git('rev-parse', 'HEAD'), revision['revision'])

    def test_missing_bundle_on_repeat(self):
        self.git('checkout', '-q', '--detach', self.target['revision'])
        self.part.unlink()
        with self.assertRaisesRegex(ValueError, 'Missing or linked file'):
            self.recover()

    def test_complete_history_count_checked_for_base_and_target(self):
        for record in (self.previous, self.target):
            self.git('checkout', '-q', '--detach', record['revision'])
            record['reachable_commits'] += 1
            self.write_spec()
            with self.assertRaisesRegex(ValueError, 'complete frozen history'):
                self.recover()
            record['reachable_commits'] -= 1
            self.write_spec()

    def test_previously_recognized_shallow_boundary_cannot_pass(self):
        # The inherited verifier allows precisely one known historical shallow
        # boundary. Use this fixture's ancestor to exercise that inherited path.
        boundary = self.ancestor['revision']
        (self.repo / '.git' / 'shallow').write_text(boundary + '\n')
        with patch.object(common, 'SHALLOW_BOUNDARY', boundary):
            self.assertTrue(common.verify_identity(self.repo, self.previous)['history_shallow'])
            with self.assertRaisesRegex(ValueError, 'complete frozen history'):
                self.recover()

    def test_dirty_target_rejected(self):
        self.git('checkout', '-q', '--detach', self.target['revision'])
        (self.repo / 'untracked').touch()
        with self.assertRaisesRegex(ValueError, 'Source is not clean'):
            self.recover()

    def test_receipt_path_and_no_overwrite(self):
        alias = self.root / 'alias'
        alias.symlink_to(self.repo, target_is_directory=True)
        dangling = self.root / 'dangling'
        dangling.symlink_to(self.repo / 'new-receipt')
        existing = self.root / 'existing'
        existing.write_text('keep')
        for path in (alias / 'receipt', self.repo / 'receipt', dangling, existing):
            with self.assertRaises(ValueError):
                self.recover(path)
        self.assertEqual(existing.read_text(), 'keep')
        self.assertTrue(dangling.is_symlink())
        self.assertEqual(self.git('status', '--porcelain'), '')

    def test_concurrent_receipt_publish_keeps_first_completed_file(self):
        destination = self.root / 'race.json'
        def publish(n):
            try:
                apply_delta.publish_receipt(destination, {'n': n}, self.repo)
                return n
            except (FileExistsError, ValueError):
                return None
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            winners = [n for n in executor.map(publish, range(4)) if n is not None]
        self.assertEqual(len(winners), 1)
        self.assertEqual(json.loads(destination.read_bytes()), {'n': winners[0]})


if __name__ == '__main__':
    unittest.main(verbosity=2)
