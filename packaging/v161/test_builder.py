"""Validate release evidence rejection and portable 1.6.1 source identity."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('release161', HERE / 'build.py')
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


class ReleaseEvidence(unittest.TestCase):
    def test_wrong_baseline_is_rejected_before_asset_copy(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            (base / 'installer').mkdir()
            (base / 'installer/release-manifest.json').write_text('{}')
            with self.assertRaisesRegex(RuntimeError, 'baseline manifest'):
                b.verify_base(base)

    def test_failed_stale_fixture_or_empty_tests_are_rejected(self):
        revision = 'a' * 40
        good = dict(passed=True, version='1.6.1', source_revision=revision,
                    source_unchanged=True, cases=[dict(passed=True)])
        for delta in (dict(passed=False), dict(version='1.6.0'), dict(source_revision='b' * 40),
                      dict(source_unchanged=False), dict(fixture_payload=True), dict(cases=[]),
                      dict(cases=[dict(passed=False)])):
            with self.subTest(delta=delta), self.assertRaisesRegex(RuntimeError, 'regression'):
                b.validate_regression({**good, **delta}, revision)
        b.validate_regression(good, revision)

    def test_proxy_rejects_stale_build_or_wrong_source_before_parsing_binary(self):
        revision = 'a' * 40
        with tempfile.TemporaryDirectory() as td:
            binary = Path(td) / 'dxgi.dll'
            binary.write_bytes(b'not a PE; must reject build evidence first')
            good = dict(passed=True, source_revision=revision, sha256=b.sha(binary),
                        bytes=binary.stat().st_size, source_matches_revision=True, source_unchanged=True,
                        source_sha256={}, source_sha256_after={})
            for delta in (dict(passed=False), dict(fixture=True), dict(source_revision='b' * 40),
                          dict(sha256='0' * 64), dict(bytes=0), dict(source_matches_revision=False),
                          dict(source_unchanged=False), dict(source_sha256={'wrong': '0' * 64})):
                with self.subTest(delta=delta), self.assertRaisesRegex(RuntimeError, 'proxy'):
                    b.validate_proxy(binary, {**good, **delta}, revision)

    def test_only_verified_dxgi_pin_changes_and_unknown_layout_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            layout = Path(td) / 'layout.ps1'
            original = b"$pins=@{'d3d9.dll'='" + b'a'*64 + b"';'dxgi.dll'='" + b'b'*64 + b"'}\r\n"
            layout.write_bytes(original)
            b.refresh_proxy_pin(layout, 'b'*64, 'c'*64)
            self.assertEqual(layout.read_bytes(), original.replace(b'b'*64, b'c'*64))
            with self.assertRaisesRegex(RuntimeError, 'DXGI pin'):
                b.refresh_proxy_pin(layout, 'b'*64, 'd'*64)
            self.assertEqual(layout.read_bytes(), original.replace(b'b'*64, b'c'*64))

    def test_source_archive_uses_161_identity_and_exact_committed_content(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / 'repo'; repo.mkdir()
            subprocess.run(['git', 'init', '-q', str(repo)], check=True)
            (repo / 'note.txt').write_bytes(b'exact tracked bytes\x00\xff')
            subprocess.run(['git', '-C', str(repo), 'add', 'note.txt'], check=True)
            subprocess.run(['git', '-C', str(repo), '-c', 'user.name=fixture', '-c',
                            'user.email=fixture@example.invalid', 'commit', '-qm', 'fixture'], check=True)
            revision = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
            out = Path(td) / 'source.zip'
            b.common.source_archive(repo, revision, out, version='1.6.1')
            with zipfile.ZipFile(out) as z:
                prefix = 'Lemmylevni-1.6.1-Kaynak/'
                self.assertEqual(z.read(prefix + 'note.txt'), b'exact tracked bytes\x00\xff')
                self.assertEqual(z.read(prefix + 'SOURCE_REVISION.txt'), (revision + '\n').encode())
                self.assertIn(b'"version": "1.6.1"', z.read(prefix + 'SOURCE-IDENTITY.json'))


if __name__ == '__main__':
    unittest.main()
