"""Offline regression for the historical installer inputs to tam-paket."""
import hashlib
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / 'tools' / 'installer_artifact.py'
WORKFLOW = ROOT / '.github' / 'workflows' / 'lemmylevni-2.yml'


def fixture(filename='KUR.bat'):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as archive:
        archive.writestr(filename, b'\x00\xff\r\n')
        archive.writestr('SHA256SUMS.txt', b'fixture')
    return buf.getvalue()


class InstallerTests(unittest.TestCase):
    def test_packaging_job(self):
        job = WORKFLOW.read_text(encoding='utf-8').split('\n  tam-paket:', 1)[1].split('\n  acilis:', 1)[0]
        self.assertNotIn('gh release download', job, 'release URLs were withdrawn')
        self.assertIn('actions: read', job)
        self.assertIn('tools/installer_artifact.py 2.1.19', job)
        self.assertIn("foreach ($version in '2.1.20','2.1.21')", job)
        self.assertIn('tools/installer_artifact.py $version', job)
        self.assertIn('upgrade220_221.ps1', job)
        self.assertIn('inventory222.py', job)

    @patch('builtins.print')  # Synthetic fixture hashes must never look like production evidence.
    def test_inputs(self, _output):
        spec = importlib.util.spec_from_file_location('installer_artifact', HELPER)
        self.assertTrue(HELPER.is_file(), 'missing pinned installer reader')
        reader = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reader)
        self.assertEqual({k: v[:2] for k, v in reader.PINS.items()}, {
            '2.1.19': (17873061821, 425732672), '2.1.20': (17996271026, 425753596),
            '2.1.21': (18039665034, 425775609), '2.1.22': (18159712774, 392057798)})
        # Independent SHA-256 values from the original release records.
        self.assertEqual({k: v[2] for k, v in reader.PINS.items()}, {
            '2.1.19': '1cece6cf5deb8fc5e1234eb1130c853fb0b003cee8d1304c8c76f364191cffda',
            '2.1.20': '1ca186d8aa2aed118312197b65b6da8bc6e0b7cde96f9a0e506f4729ddf3f90c',
            '2.1.21': 'c210936074d3862b5467ac905cf892b50c9c170ef94438c749040bacc885feea',
            '2.1.22': '5896b270fc4c8571e93f5c98249c9cf6274447eb6840eb3e814bd8f26a790759'})
        good = fixture()
        for version, (artifact_id, _, _) in reader.PINS.items():
            for case in ('raw', 'short', 'wrong digest', 'nested', '404', 'transient'):
                with self.subTest(version=version, case=case), tempfile.TemporaryDirectory() as temp:
                    data = fixture('inner.zip') if case == 'nested' else good
                    body = {'short': data[:-1], 'wrong digest': data[:-1] + b'!'}.get(case, data)
                    pin = (artifact_id, len(data), hashlib.sha256(data).hexdigest())
                    calls = []

                    def mock_gh(command, *, stdout, check, timeout):
                        calls.append(command)
                        self.assertEqual(command, ['gh', 'api',
                            f'repos/temelturhandestanoglu-beep/lemm-v1-/actions/artifacts/{artifact_id}/zip'])
                        self.assertTrue(check)
                        self.assertGreater(timeout, 0)
                        if case == '404' or (case == 'transient' and len(calls) == 1):
                            stdout.write(b'partial')
                            raise subprocess.CalledProcessError(1, command)
                        stdout.write(body)

                    out = Path(temp) / 'installer.zip'
                    out.write_bytes(b'old')
                    with patch.dict(reader.PINS, {version: pin}), patch.object(subprocess, 'run', mock_gh), \
                            patch('time.sleep'):
                        if case in ('raw', 'transient'):
                            reader.fetch(version, out)
                            self.assertEqual(out.read_bytes(), good)
                            self.assertEqual(len(calls), 2 if case == 'transient' else 1)
                        else:
                            with self.assertRaises((RuntimeError, subprocess.CalledProcessError)):
                                reader.fetch(version, out)
                            self.assertEqual(out.read_bytes(), b'old')
                            self.assertTrue(calls)
                        self.assertEqual(list(Path(temp).iterdir()), [out])
        with patch.object(subprocess, 'run') as never:
            with self.assertRaises(KeyError):
                reader.fetch('latest', Path('unused'))
            never.assert_not_called()


if __name__ == '__main__':
    unittest.main()
