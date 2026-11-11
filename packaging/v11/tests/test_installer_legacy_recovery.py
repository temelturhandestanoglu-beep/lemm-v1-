"""Real old-package transactions remain recoverable after stricter target admission.

Set LEMMYLEVNI_LEGACY_PACKAGE to the unmodified 1.4.0 package. Actual package
bytes, hashes, snapshots and journals are used; no PE fixture is executed.
"""
import hashlib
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
LEGACY_PACKAGE = os.environ.get('LEMMYLEVNI_LEGACY_PACKAGE')
HARNESS = r'''
param([string]$Installer,[string]$Package,[string]$Target,[string]$Action,[string]$CrashAt='')
$ErrorActionPreference='Stop'
. (Join-Path $Installer 'transaction.ps1')
. (Join-Path $Installer 'assets.ps1')
if($CrashAt){function H024-Checkpoint($Name){if($Name -eq $CrashAt){[Environment]::Exit(99)}}}
$code=''
try{Invoke-H024 -Package $Package -Target $Target -Action $Action -Mode mfg|Out-Null}
catch{$code=[string]$_.Exception.Data['H024Code'];if(-not $code){throw}}
Write-Output ('RESULT:'+ (ConvertTo-Json -Compress @{code=$code}))
'''


def inventory(root, *, history=False):
    result = {}
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root).as_posix()
        if not history and relative.split('/')[0] == 'lemmylevni-h024-history':
            continue
        if path.is_file():
            with path.open('rb') as stream:
                result[relative] = ('file', hashlib.file_digest(stream, 'sha256').hexdigest())
        elif path.is_dir():
            result[relative] = ('directory',)
    return result


@unittest.skipUnless(PWSH and LEGACY_PACKAGE,
    'Requires PowerShell and LEMMYLEVNI_LEGACY_PACKAGE; no legacy transaction was executed.')
class LegacyTargetRecovery(unittest.TestCase):
    @classmethod
    def execute(cls, game, action, *, legacy=False, crash_at=''):
        installer = cls.package / 'installer/h024' if legacy else ROOT / 'packaging/h024/overlay/installer/h024'
        command = [PWSH, '-NoProfile', '-NonInteractive', '-File', str(cls.harness),
            '-Installer', str(installer), '-Package', str(cls.package),
            '-Target', str(game / 'Game.exe'), '-Action', action, '-CrashAt', crash_at]
        result = subprocess.run(command, capture_output=True, text=True,
            env=dict(os.environ, TMPDIR=str(cls.root / 'temporary'),
                     POWERSHELL_TELEMETRY_OPTOUT='1'))
        if result.returncode == 99:
            return 99, ''
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)
        record = next(line[7:] for line in result.stdout.splitlines() if line.startswith('RESULT:'))
        return 0, json.loads(record)['code']

    @classmethod
    def setUpClass(cls):
        cls.package = Path(LEGACY_PACKAGE).resolve()
        cls.directory = tempfile.TemporaryDirectory(prefix='lemmylevni-legacy-recovery-')
        cls.addClassCleanup(cls.directory.cleanup)
        cls.root = Path(cls.directory.name)
        (cls.root / 'temporary').mkdir()
        cls.harness = cls.root / 'invoke.ps1'
        cls.harness.write_text(HARNESS, encoding='utf-8-sig')
        cls.baseline = cls.root / 'historical-install'
        cls.baseline.mkdir()
        image = bytearray(pe_bytes(['d3d11.dll'], 0x8664))
        flags = struct.unpack_from('<H', image, 0x80 + 22)[0] | 0x2000
        struct.pack_into('<H', image, 0x80 + 22, flags)
        (cls.baseline / 'Game.exe').write_bytes(image)
        (cls.baseline / 'dxgi.dll').write_bytes(b'original game proxy bytes')
        (cls.baseline / 'OptiScaler.ini').write_bytes(b'[User]\nKeep=1\n')
        (cls.baseline / 'save.bin').write_bytes(b'original user save')
        cls.original = inventory(cls.baseline)
        outcome = cls.execute(cls.baseline, 'install', legacy=True)
        if outcome != (0, ''):
            raise AssertionError('The original installer did not create the historical state: ' + str(outcome))
        state = json.loads((cls.baseline / 'lemmylevni-h024-history/state.json').read_text(encoding='utf-8-sig'))
        if state['status'] != 'installed':
            raise AssertionError('No real installed journal was created.')

    def setUp(self):
        self.game = self.root / self._testMethodName
        shutil.copytree(self.baseline, self.game)
        self.addCleanup(shutil.rmtree, self.game)

    def assert_removal(self, action, status):
        self.assertEqual(self.execute(self.game, action), (0, ''))
        self.assertEqual(inventory(self.game), self.original)
        state = json.loads((self.game / 'lemmylevni-h024-history/state.json').read_text(encoding='utf-8-sig'))
        self.assertEqual(state['status'], status)

    def test_old_dll_target_can_be_undone(self):
        self.assert_removal('undo', 'undone')

    def test_old_dll_target_can_be_uninstalled(self):
        self.assert_removal('uninstall', 'uninstalled')

    def test_old_initial_install_can_be_rolled_back(self):
        self.assert_removal('rollback', 'undone')

    def test_real_interrupted_old_transaction_can_be_recovered(self):
        before = inventory(self.game)
        self.assertEqual(self.execute(self.game, 'undo', legacy=True, crash_at='write-1'), (99, ''))
        pending = self.game / 'lemmylevni-h024-history/pending.json'
        self.assertTrue(pending.is_file(), 'No genuine pending transaction was produced.')
        self.assertEqual(self.execute(self.game, 'recover'), (0, ''))
        self.assertFalse(pending.exists())
        self.assertEqual(inventory(self.game), before)

    def test_changed_target_hash_still_blocks_undo(self):
        target = self.game / 'Game.exe'
        target.write_bytes(target.read_bytes() + b'changed target')
        before = inventory(self.game, history=True)
        self.assertEqual(self.execute(self.game, 'undo'), (0, 'H024.StateInvalid'))
        self.assertEqual(inventory(self.game, history=True), before)

    def test_changed_saved_inventory_still_blocks_uninstall(self):
        history = self.game / 'lemmylevni-h024-history'
        state = json.loads((history / 'state.json').read_text(encoding='utf-8-sig'))
        saved = history / state['generation'] / 'before' / 'dxgi.dll'
        saved.write_bytes(b'changed backup')
        before = inventory(self.game, history=True)
        self.assertEqual(self.execute(self.game, 'uninstall'), (0, 'H024.InventoryChanged'))
        self.assertEqual(inventory(self.game, history=True), before)


if __name__ == '__main__':
    unittest.main()
