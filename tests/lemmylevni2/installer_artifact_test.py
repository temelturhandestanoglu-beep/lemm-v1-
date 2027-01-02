"""Offline regression for the installers the package job reads: the permanent base and the temporary historical copies."""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / 'tools' / 'installer_artifact.py'
WORKFLOW = ROOT / '.github' / 'workflows' / 'lemmylevni-2.yml'
HISTORY = ROOT / 'tests' / 'lemmylevni2' / 'gecmis223.ps1'
REPO = 'temelturhandestanoglu-beep/lemm-v1-'


def fixture(filename='KUR.bat'):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as archive:
        archive.writestr(filename, b'\x00\xff\r\n')
        archive.writestr('SHA256SUMS.txt', b'fixture')
    return buf.getvalue()


def wrap(data, *names):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as archive:
        for name in names:
            archive.writestr(name, data)
    return buf.getvalue()


def load():
    spec = importlib.util.spec_from_file_location('installer_artifact', HELPER)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    return reader


def pin(data):
    return len(data), hashlib.sha256(data).hexdigest()


INSTALLER = 'Lemmylevni-2.1.20-Tam-Kurulum.zip'


class GitHub:
    """gh as the helper calls it. state: here, expired, deleted or denied; fail: downloads that break first."""

    def __init__(self, body, state='here', fail=0, assets=(('SHA256SUMS.txt', 41), (INSTALLER, 42))):
        self.body, self.state, self.fail, self.assets, self.calls = body, state, fail, assets, []

    def run(self, command, *, stdout, timeout, check=False, stderr=None):
        assert timeout > 0
        self.calls.append(command)
        if '/releases/tags/' in command[-1]:
            if self.state != 'here':
                raise subprocess.CalledProcessError(1, command)
            found = {'assets': [{'name': n, 'id': i} for n, i in self.assets]}
            return subprocess.CompletedProcess(command, 0, json.dumps(found).encode(), b'')
        if self.binary(command):
            assert check
            if self.state != 'here' or len(self.downloads()) <= self.fail:
                stdout.write(b'partial')
                raise subprocess.CalledProcessError(1, command)
            stdout.write(self.body)
            return None
        listing = command[-1].endswith('?per_page=1')
        if self.state == 'denied' or (self.state == 'deleted' and not listing):
            return subprocess.CompletedProcess(command, 1, b'{"message":"Not Found","status":"404"}', b'')
        return subprocess.CompletedProcess(command, 0, json.dumps({'expired': self.state == 'expired'}).encode(), b'')

    @staticmethod
    def binary(command):
        return '/releases/assets/' in command[-1] or command[-1].endswith('/zip')

    def downloads(self):
        return [c for c in self.calls if self.binary(c)]


class InstallerTests(unittest.TestCase):
    def test_packaging_job(self):
        text = WORKFLOW.read_text(encoding='utf-8')
        job = text.split('\n  tam-paket:', 1)[1].split('\n  acilis:', 1)[0]
        self.assertIn('actions: read', job)
        first = job.index('tools/installer_artifact.py 2.1.20 "$RUNNER_TEMP/onceki.zip"')
        self.assertLess(first, job.index('lemmylevni-tam-paket.py assemble'), 'models before the permanent base')
        self.assertEqual(job.count('installer_artifact.py'), 1, 'only gecmis223.ps1 may read a temporary copy')
        self.assertIn('ONCEKI_SURUM: 2.1.20-lemmylevni', job)
        self.assertEqual(job.count('-PreviousZip'), 3)
        self.assertNotIn('actions/artifacts/18085653776', text, 'a test build that expires')
        # The player's own package is uploaded after the history, so a broken upgrade can never be published as a candidate.
        self.assertLess(job.index('gecmis223.ps1'), job.index('name: Single test download'))
        history = HISTORY.read_text(encoding='utf-8-sig')
        self.assertIn("foreach ($version in '2.1.19', '2.1.21', '2.1.22')", history)
        gone, other = history.index('if ($code -eq 3)'), history.index('if ($code -ne 0) { throw')
        self.assertLess(gone, other)
        skipped = history[gone:other]
        self.assertEqual((skipped.count('ÇALIŞTIRILAMADI'), skipped.count('::warning::'), skipped.count('continue')), (2, 1, 1))
        self.assertNotIn('GEÇTİ', skipped)

    def test_pins(self):
        reader = load()
        # Independent sizes and SHA-256 values from the original release records.
        self.assertEqual(reader.PINS, {
            '2.1.19': (425732672, '1cece6cf5deb8fc5e1234eb1130c853fb0b003cee8d1304c8c76f364191cffda'),
            '2.1.20': (425753596, '1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c'),
            '2.1.21': (425775609, 'c210936074d3862b5467ac905cf892b50c9c170ef94438c749040bacc885feea'),
            '2.1.22': (392057798, '5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759')})
        self.assertEqual(reader.RELEASES, {'2.1.20': 'lemmylevni-2.1.20'})
        self.assertEqual({v: c[0] for v, c in reader.COPIES.items()},
                         {'2.1.19': 18462926364, '2.1.21': 18461514744, '2.1.22': 18462536751})
        # A stored single-entry ZIP adds the same few bytes around each installer.
        self.assertEqual({c[1] - reader.PINS[v][0] for v, c in reader.COPIES.items()}, {180})
        self.assertEqual(reader.RELEASES.keys() | reader.COPIES.keys(), reader.PINS.keys())
        self.assertFalse(reader.RELEASES.keys() & reader.COPIES.keys())

    def attempt(self, version, server, installer, copy=None):
        """-> (error, destination bytes, left files)"""
        reader = load()
        patches = [patch.dict(reader.PINS, {version: pin(installer)}), patch.object(subprocess, 'run', server.run),
                   patch.object(reader.time, 'sleep')]
        if copy is not None:
            patches.append(patch.dict(reader.COPIES, {version: (reader.COPIES[version][0], *pin(copy))}))
        with tempfile.TemporaryDirectory() as temp, contextlib.ExitStack() as stack:
            for item in patches:
                stack.enter_context(item)
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))  # synthetic hashes are not evidence
            out = Path(temp) / 'installer.zip'
            out.write_bytes(b'old')
            try:
                reader.fetch(version, out)
                error = None
            except Exception as caught:  # noqa: BLE001
                error = caught
            return error, out.read_bytes(), [p.name for p in Path(temp).iterdir()], reader

    def test_release(self):
        good = fixture()
        for case, body, fail in (('raw', good, 0), ('transient', good, 1), ('short', good[:-1], 0),
                                 ('changed', good[:-1] + b'!', 0), ('always failing', good, 9)):
            with self.subTest(case=case):
                server = GitHub(body, fail=fail)
                error, data, left, reader = self.attempt('2.1.20', server, good)
                self.assertEqual(left, ['installer.zip'])
                self.assertEqual(server.calls[:2], [
                    ['gh', 'api', f'repos/{REPO}/releases/tags/lemmylevni-2.1.20'],
                    ['gh', 'api', '-H', 'Accept: application/octet-stream', f'repos/{REPO}/releases/assets/42']])
                if case in ('raw', 'transient'):
                    self.assertIsNone(error)
                    self.assertEqual(data, good)
                else:
                    self.assertIsInstance(error, RuntimeError)
                    self.assertEqual(data, b'old')
        for state in ('expired', 'deleted', 'denied'):   # The permanent base can never be reported as merely gone.
            error, data, _, reader = self.attempt('2.1.20', GitHub(good, state), good)
            self.assertIsInstance(error, RuntimeError)
            self.assertNotIsInstance(error, reader.CopyGone)
        for assets in ((), ((INSTALLER, 42), (INSTALLER, 43))):
            server = GitHub(good, assets=assets)
            self.assertIsInstance(self.attempt('2.1.20', server, good)[0], RuntimeError)
            self.assertEqual(server.downloads(), [])
        bare = fixture('inner.zip')
        self.assertIsInstance(self.attempt('2.1.20', GitHub(bare), bare)[0], RuntimeError)

    def test_copies(self):
        good = fixture()
        for version in ('2.1.19', '2.1.21', '2.1.22'):
            entry = f'Lemmylevni-{version}-Tam-Kurulum.zip'
            held = wrap(good, entry)
            with self.subTest(version=version):
                server = GitHub(held, fail=1)
                error, data, left, reader = self.attempt(version, server, good, held)
                self.assertIsNone(error)
                self.assertEqual((data, left), (good, ['installer.zip']))
                self.assertEqual(server.downloads()[0],
                                 ['gh', 'api', f'repos/{REPO}/actions/artifacts/{reader.COPIES[version][0]}/zip'])
            bad = {'changed copy': (held, held[:-1] + b'!'), 'short copy': (held, held[:-1]),
                   'other installer inside': (wrap(good[:-1] + b'!', entry),) * 2,
                   'second entry': (wrap(good, entry, 'extra.txt'),) * 2, 'other name': (wrap(good, 'x.zip'),) * 2,
                   'installer not wrapped': (good, good)}
            for case, (pinned, body) in bad.items():
                with self.subTest(version=version, case=case):
                    error, data, left, reader = self.attempt(version, GitHub(body), good, pinned)
                    self.assertIsInstance(error, RuntimeError)
                    self.assertNotIsInstance(error, reader.CopyGone)
                    self.assertEqual((data, left), (b'old', ['installer.zip']))
            for state, gone in (('expired', True), ('deleted', True), ('denied', False)):
                with self.subTest(version=version, state=state):
                    error, data, left, reader = self.attempt(version, GitHub(held, state), good, held)
                    self.assertEqual(isinstance(error, reader.CopyGone), gone)
                    self.assertIsInstance(error, RuntimeError)
                    self.assertEqual((data, left), (b'old', ['installer.zip']))

    def test_exit_codes(self):
        for state, want in (('expired', 3), ('deleted', 3)):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as temp, \
                    patch.object(subprocess, 'run', GitHub(b'', state).run), patch('time.sleep'), \
                    patch.object(sys, 'argv', [str(HELPER), '2.1.22', str(Path(temp) / 'x.zip')]), \
                    contextlib.redirect_stderr(io.StringIO()) as text, self.assertRaises(SystemExit) as stop:
                runpy.run_path(str(HELPER), run_name='__main__')
            self.assertEqual(stop.exception.code, want)
            self.assertIn('NOT RUN', text.getvalue())
        with tempfile.TemporaryDirectory() as temp, patch.object(subprocess, 'run', GitHub(b'', 'denied').run), \
                patch('time.sleep'), patch.object(sys, 'argv', [str(HELPER), '2.1.22', str(Path(temp) / 'x.zip')]), \
                self.assertRaises(RuntimeError):
            runpy.run_path(str(HELPER), run_name='__main__')
        reader = load()
        with patch.object(subprocess, 'run') as never:
            with self.assertRaises(KeyError):
                reader.fetch('latest', Path('unused'))
            never.assert_not_called()


if __name__ == '__main__':
    unittest.main()
