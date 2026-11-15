"""Run the real component integrity UI against nonexecuted PE/data fixtures."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
PWSH = os.environ.get('PWSH') or shutil.which('pwsh')
spec = importlib.util.spec_from_file_location('status_pe', ROOT / 'packaging/v11/tests/fixtures.py')
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)


@unittest.skipUnless(PWSH, 'Real PowerShell required for component integrity UI test')
class ComponentStatus(unittest.TestCase):
    def test_user_anr_ini_is_mutable_but_required_and_provider_bytes_stay_verified(self):
        with tempfile.TemporaryDirectory(prefix='anr-status155-') as temporary:
            root = Path(temporary)
            image = bytearray(fixtures.pe_bytes([], 0x8664))
            image[0x96:0x98] = (0x2022).to_bytes(2, 'little')
            dll = root / 'provider.dll'
            dll.write_bytes(image)
            result = subprocess.run([PWSH, '-NoProfile', '-File',
                str(Path(__file__).with_name('component-status.Tests.ps1')),
                '-Source', str(ROOT), '-Work', str(root), '-Dll', str(dll)],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('PASS x64/x86 actual component UI', result.stdout)


if __name__ == '__main__':
    unittest.main()
