import base64
import contextlib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common
import transfer


def sha(data):
    return hashlib.sha256(data).hexdigest()


def record(data):
    return {'bytes': len(data), 'sha256': sha(data)}


class InputTests(unittest.TestCase):
    def test_git_failure_preserves_redacted_diagnostic_output(self):
        diagnostic = (b'error: missing tree 0123456789abcdef\n'
                      b'Authorization: Bearer private-header\nGITHUB_TOKEN=ghp_private\n'
                      b'https://example.test/object?sig=private\n')
        error = subprocess.CalledProcessError(3, ['git', 'fsck'], output=diagnostic)
        captured = io.StringIO()
        with patch('common.subprocess.check_output', side_effect=error), contextlib.redirect_stderr(captured):
            with self.assertRaisesRegex(ValueError, 'fsck.*exit 3'):
                common.git(Path('/local/test'), 'fsck', '--full', '--strict')
        self.assertIn('missing tree 0123456789abcdef', captured.getvalue())
        for secret in ('private-header', 'ghp_private', 'sig=private'):
            self.assertNotIn(secret, captured.getvalue())

    def test_join_verifies_before_making_destination(self):
        # A corrupt final fragment must never leave a partially trusted bundle.
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            encoded = base64.b64encode(b'exact bytes')
            (root / 'part-000.b64').write_bytes(encoded)
            meta = dict(name='source.bundle', ref='HEAD', **record(b'exact bytes'), parts=[
                dict(path='part-000.b64', encoded=record(encoded), decoded=record(b'exact bytes'))])
            output = root / 'source.bundle'
            (root / 'part-000.b64').write_bytes(base64.b64encode(b'wrong bytes'))
            with self.assertRaises(ValueError):
                common.materialize_bundle(root, meta, output)
            self.assertFalse(output.exists())
            (root / 'part-000.b64').write_bytes(encoded)
            common.materialize_bundle(root, meta, output)
            self.assertEqual(output.read_bytes(), b'exact bytes')
            with self.assertRaises(ValueError):
                common.materialize_bundle(root, meta, output)

    def test_linked_and_traversing_inputs_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'real').write_text('content')
            (root / 'link').symlink_to(root / 'real')
            for path in ('../real', '/real', 'a/../real', 'link', 'a\\b'):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    common.regular_file(root, path)

    def test_redaction_removes_credentials_and_signed_query_strings(self):
        text = ('Authorization: Bearer abc123\nGITHUB_TOKEN=ghp_private_value\n'
                'download https://example.test/file?sig=private&expires=1 complete 7/7\n'
                'explicit-secret')
        result = common.redact_text(text, ('explicit-secret',))
        for private in ('abc123', 'ghp_private_value', 'sig=', 'expires=1', 'explicit-secret'):
            self.assertNotIn(private, result)
        self.assertIn('complete 7/7', result)
        data = common.sanitize_json({'resolved_url': 'https://private.test/?token=secret',
                                     'result': {'count': 7, 'token': 'private'}, 'link': 'https://a/b?sig=x'})
        self.assertEqual(data['result']['count'], 7)
        self.assertNotIn('resolved_url', data)
        self.assertNotIn('private', json.dumps(data))
        self.assertNotIn('?sig=', json.dumps(data))

    def test_snapshot_checks_real_git_bytes_and_modes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            (root / 'file.txt').write_text('first\n')
            subprocess.run(['git', '-C', str(root), 'add', '.'], check=True)
            subprocess.run(['git', '-C', str(root), '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                            'commit', '-qm', 'test'], check=True)
            result = common.source_identity(root)
            self.assertEqual(result['tracked_files'], 1)
            self.assertEqual(result['file_content_bytes'], 6)
            self.assertEqual(result['revision'], subprocess.check_output(
                ['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip())
            (root / 'file.txt').write_text('second\n')
            with self.assertRaises(ValueError):
                common.source_identity(root)


class TransferTests(unittest.TestCase):
    def context(self):
        return dict(repository='temelturhandestanoglu-beep/lemm-v1-',
                    ref='refs/heads/work/v2381-recovery-20261125',
                    revision='1' * 40, product_revision='2' * 40,
                    run_id='123', run_attempt='1', job='product-build')

    def test_real_roundtrip_and_tampered_fragment_rejection(self):
        data = bytes(range(256)) * 2000
        context = self.context()
        manifest, parts = transfer.make_manifest(data, context)
        output = io.BytesIO()
        transfer.recover(manifest, parts, context, len(data), sha(data), output)
        self.assertEqual(output.getvalue(), data)
        parts[-1] = b'X' + parts[-1][1:]
        output = io.BytesIO()
        with self.assertRaises(ValueError):
            transfer.recover(manifest, parts, context, len(data), sha(data), output)
        self.assertEqual(output.getvalue(), b'')

    def test_wrong_repository_or_branch_cannot_publish(self):
        for key, value in [('repository', 'other/repo'), ('ref', 'refs/heads/main'),
                           ('job', 'other-job'), ('run_id', '../unsafe')]:
            context = self.context()
            context[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                transfer.make_manifest(b'bytes', context)

    def test_publish_only_uses_new_scoped_branch_and_manifest_bound_blobs(self):
        # Only the HTTP boundary is replaced; hashing, tree construction and refs run for real.
        calls = []
        def post(endpoint, body):
            calls.append((endpoint, body))
            if endpoint == 'git/blobs':
                data = base64.b64decode(body['content'], validate=True)
                return {'sha': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()}
            if endpoint == 'git/trees':
                return {'sha': '3' * 40}
            if endpoint == 'git/commits':
                return {'sha': '4' * 40}
            if endpoint == 'git/refs':
                return {'ref': body['ref'], 'object': {'sha': body['sha']}}
            raise AssertionError(endpoint)
        result = transfer.publish(b'archive bytes', self.context(), {'passed': True}, post=post)
        self.assertEqual(result['output_ref'], 'refs/heads/build/v2381-recovery-123-1')
        self.assertEqual(calls[-1], ('git/refs', {'ref': result['output_ref'], 'sha': '4' * 40}))
        self.assertEqual([body['parents'] for endpoint, body in calls if endpoint == 'git/commits'], [['1' * 40]])
        tree = next(body['tree'] for endpoint, body in calls if endpoint == 'git/trees')
        self.assertEqual({item['path'] for item in tree}, {'payload/0000.bin', 'manifest.json', 'summary.json'})
        self.assertTrue(all(item['mode'] == '100644' for item in tree))
        calls.clear()
        summary = transfer.publish_summary(self.context(), {'passed': False, 'error': 'Compiler failed'}, post=post)
        self.assertEqual(summary['output_ref'], 'refs/heads/build/v2381-recovery-status-123-1')
        tree = next(body['tree'] for endpoint, body in calls if endpoint == 'git/trees')
        self.assertEqual([item['path'] for item in tree], ['summary.json'])
        calls.clear()
        with self.assertRaisesRegex(ValueError, 'Unreviewed output kind'):
            transfer.publish(b'bytes', self.context(), {}, post=post, output_kind='outside')
        self.assertEqual(calls, [])


if __name__ == '__main__':
    unittest.main()
