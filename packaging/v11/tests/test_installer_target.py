"""Exercise target admission through the production installer, without loading PE fixtures."""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from fixtures import pe_bytes

ROOT = Path(__file__).resolve().parents[3]
PWSH = os.environ.get('PWSH') or shutil.which('pwsh') or shutil.which('powershell')
HARNESS = r'''
param([string]$Source,[string]$Target,[string]$Action)
$ErrorActionPreference='Stop'
. (Join-Path $Source 'packaging/h024/overlay/installer/h024/transaction.ps1')
$code=''
try{Invoke-H024 -Package (Join-Path $Source 'packaging/h024/overlay') -Target $Target -Action $Action -Mode mfg|Out-Null}
catch{$code=[string]$_.Exception.Data['H024Code'];if(-not $code){$code=$_.Exception.GetType().FullName}}
ConvertTo-Json -Compress @{code=$code}
'''


@unittest.skipUnless(PWSH, 'PowerShell is required; no Windows or GPU execution is claimed.')
class InstallerTargetRole(unittest.TestCase):
    def run_target(self, machine, *, dll=False, executable=True, action='recover'):
        with tempfile.TemporaryDirectory(prefix='lemmylevni-target-') as directory:
            root = Path(directory)
            game = root / 'oyun [çığ]'
            game.mkdir()
            target = game / 'Game.exe'
            image = bytearray(pe_bytes(['d3d11.dll'], machine))
            flags = struct.unpack_from('<H', image, 0x80 + 22)[0]
            flags = flags | 0x2000 if dll else flags & ~0x2000
            flags = flags | 0x0002 if executable else flags & ~0x0002
            struct.pack_into('<H', image, 0x80 + 22, flags)
            target.write_bytes(image)
            (game / 'OptiScaler.ini').write_bytes(b'[User]\nKeep=1\n')
            backup = game / 'onceki-yedek'
            backup.mkdir()
            (backup / 'save.bin').write_bytes(b'keep original backup')
            before = {str(p.relative_to(game)): p.read_bytes() for p in game.rglob('*') if p.is_file()}
            harness = root / 'invoke.ps1'
            harness.write_text(HARNESS, encoding='utf-8-sig')
            result = subprocess.run([PWSH, '-NoProfile', '-NonInteractive', '-File', str(harness),
                '-Source', str(ROOT), '-Target', str(target), '-Action', action],
                capture_output=True, text=True, env=dict(os.environ, POWERSHELL_TELEMETRY_OPTOUT='1'))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            after = {str(p.relative_to(game)): p.read_bytes() for p in game.rglob('*') if p.is_file()}
            self.assertEqual(after, before, 'Target rejection/recovery changed game files, settings or backups.')
            return json.loads(result.stdout.strip().splitlines()[-1])['code']

    def test_valid_executable_reaches_read_only_recovery(self):
        for machine in (0x14C, 0x8664):
            with self.subTest(machine=machine):
                self.assertEqual(self.run_target(machine), '')

    def test_dll_renamed_exe_is_rejected_before_install_or_update(self):
        for machine in (0x14C, 0x8664):
            for action in ('install', 'update'):
                with self.subTest(machine=machine, action=action):
                    self.assertEqual(self.run_target(machine, dll=True, action=action), 'H024.TargetRole')

    def test_pe_without_executable_image_flag_is_rejected(self):
        for machine in (0x14C, 0x8664):
            with self.subTest(machine=machine):
                self.assertEqual(self.run_target(machine, executable=False, action='install'), 'H024.TargetRole')

    def test_legacy_role_can_reach_read_only_recovery(self):
        for machine in (0x14C, 0x8664):
            for dll, executable in ((True, True), (False, False)):
                with self.subTest(machine=machine, dll=dll):
                    self.assertEqual(self.run_target(machine, dll=dll, executable=executable), '')


if __name__ == '__main__':
    unittest.main()
