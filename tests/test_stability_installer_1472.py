"""Exercise the actual reversible 1.4.7.2 PowerShell installer (no GPU).

Tiny PE files are architecture/hash fixtures, never executed. Set STABILITY_PWSH
for another runtime; by default use the repository's PowerShell 7.4.6.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import time
import unittest

REPO = Path(__file__).resolve().parents[1]
PWSH = os.environ.get('STABILITY_PWSH', str(REPO.parent / 'tools/pwsh-7.4.6/pwsh'))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pe(label, machine=0x8664):
    data = bytearray(256)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 0x3c, 0x80)
    data[0x80:0x84] = b'PE\0\0'
    struct.pack_into('<H', data, 0x84, machine)
    return bytes(data) + label.encode()


class StabilityInstaller(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.package = self.root / 'package'
        self.package.mkdir()
        self.script = self.package / 'installer.ps1'
        source = REPO / 'packaging/stability1472/installer.ps1'
        if source.exists():
            shutil.copy2(source, self.script)
        self.game = self.root / 'Oyun Çığlığı [örnek]'
        self.game.mkdir()
        (self.game / 'game.exe').write_bytes(pe('game'))
        self.old_core, self.new_core = pe('old 1471'), pe('new stability 1472')
        self.core = self.game / 'dxgi.dll'
        self.core.write_bytes(self.old_core)
        self.ini = self.game / 'OptiScaler.ini'
        self.before_ini = b'\xef\xbb\xbf; user modified since 1471\r\n[FrameGen]\r\nFGOutput=xefg\r\n[NR]\r\nQuality=2\r\n'
        self.ini.write_bytes(self.before_ini)
        self.payload = self.package / 'payload'
        self.payload.mkdir()
        (self.payload / 'OptiScaler.dll').write_bytes(self.new_core)
        self.backup = self.game / '.lemmylevni-1472-backup'
        self.old_backup = self.game / '.lemmylevni-anr147-backup'
        self.old_backup.mkdir()
        (self.old_backup / 'journal.json').write_bytes(b'previous transaction: preserve verbatim')
        (self.old_backup / 'core.before').write_bytes(pe('pre ANR core'))
        (self.old_backup / 'ini.before').write_bytes(b'pre ANR settings')
        self.provider = self.game / 'custom/Apex Neural Rendering FG/dlssg'
        self.provider.mkdir(parents=True)
        (self.provider / 'nvngx_dlssg.dll').write_bytes(pe('existing ANR'))
        (self.provider / 'nr_fg.ini').write_bytes(b'user customized provider')
        self.protected = self.snapshot_protected()
        self.make_manifest()

    def snapshot_protected(self):
        return {p.relative_to(self.game).as_posix(): p.read_bytes()
                for directory in (self.old_backup, self.provider)
                for p in directory.rglob('*') if p.is_file()}

    def make_manifest(self, x86=False):
        manifest = dict(schemaVersion=1, packageId='lemmylevni-1.4.7.2-stability',
                        corePath='OptiScaler.dll', compatibleCoreSha256=[sha(self.old_core)],
                        files=[dict(path=p.relative_to(self.payload).as_posix(), sha256=sha(p.read_bytes()))
                               for p in sorted(self.payload.rglob('*')) if p.is_file()])
        if x86:
            manifest.update(x86ProxyPath='x86/dxgi.dll', compatibleProxySha256=[sha(self.old_proxy)])
        (self.package / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')

    def run_installer(self, action='Install', *args):
        return subprocess.run([PWSH, '-NoProfile', '-NonInteractive', '-File', str(self.script),
                               '-Action', action, '-Game', str(self.game), *map(str, args)],
                              capture_output=True, text=True, timeout=45)

    def success(self, action='Install', *args):
        result = self.run_installer(action, *args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def failure(self, marker, action='Install', *args):
        result = self.run_installer(action, *args)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(marker, result.stdout + result.stderr)

    def assert_untouched(self):
        self.assertEqual(self.core.read_bytes(), self.old_core)
        self.assertEqual(self.ini.read_bytes(), self.before_ini)
        self.assertEqual(self.snapshot_protected(), self.protected)
        self.assertFalse(self.backup.exists())

    def make_x86(self):
        (self.game / 'game.exe').write_bytes(pe('x86 game', 0x14c))
        self.core.unlink()
        runtime = self.game / 'OptiScaler64'
        runtime.mkdir()
        self.core = runtime / 'OptiScaler.dll'
        self.core.write_bytes(self.old_core)
        self.ini.rename(runtime / 'OptiScaler.ini')
        self.ini = runtime / 'OptiScaler.ini'
        (runtime / 'OptiScalerDx9Host.exe').write_bytes(pe('existing x64 bridge host'))
        (runtime / 'dlssnr-small.bin').write_bytes(b'existing model weights')
        (runtime / 'MochizukiNrRuntime.dll').write_bytes(pe('existing NR runtime'))
        self.proxy = self.game / 'dxgi.dll'
        self.old_proxy, self.new_proxy = pe('known old proxy', 0x14c), pe('new proxy', 0x14c)
        self.proxy.write_bytes(self.old_proxy)
        (self.payload / 'x86').mkdir()
        (self.payload / 'x86/dxgi.dll').write_bytes(self.new_proxy)
        self.make_manifest(x86=True)

    def journal(self):
        return json.loads((self.backup / 'journal.json').read_text(encoding='utf-8-sig'))

    def write_journal(self, journal):
        (self.backup / 'journal.json').write_text(json.dumps(journal), encoding='utf-8')

    def test_install_repeat_undo_keeps_current_ini_and_previous_backup(self):
        self.success()
        self.assertEqual(self.core.read_bytes(), self.new_core)
        self.assertEqual(self.ini.read_bytes(), self.before_ini)
        self.assertEqual((self.backup / 'ini.before').read_bytes(), self.before_ini)
        journal = (self.backup / 'journal.json').read_bytes()
        self.success()
        self.assertEqual((self.backup / 'journal.json').read_bytes(), journal)
        self.assertEqual(self.snapshot_protected(), self.protected)
        self.success('Undo')
        self.assert_untouched()

    def test_each_provider_selection_and_unusual_ini_encoding_are_untouched(self):
        for provider in ('Apex Neural Rendering FG', 'xefg', 'nr', 'fsrfg'):
            with self.subTest(provider=provider):
                self.before_ini = ('[FrameGen]\r\nFGNvngxReplacement=' + provider + '\r\nFGOutput=' + provider).encode('utf-16') + b'\x00'
                self.ini.write_bytes(self.before_ini)
                self.success()
                self.assertEqual(self.ini.read_bytes(), self.before_ini)
                self.success('Undo')
                self.assert_untouched()

    def test_edits_since_upgrade_survive_repeat_and_undo(self):
        self.success()
        changed = self.before_ini + b'; edits after upgrade\n'
        self.ini.write_bytes(changed)
        self.success()
        self.success('Undo')
        self.assertEqual(self.ini.read_bytes(), changed)
        self.assertEqual(self.core.read_bytes(), self.old_core)

    def test_unknown_core_is_rejected_without_backup_or_mutation(self):
        unknown = pe('unrecognized user core')
        self.core.write_bytes(unknown)
        self.failure('STABILITY_CORE')
        self.assertEqual(self.core.read_bytes(), unknown)
        self.assertEqual(self.ini.read_bytes(), self.before_ini)
        self.assertFalse(self.backup.exists())

    def test_changed_core_blocks_undo_before_any_write(self):
        self.success()
        unknown = pe('changed after install')
        self.core.write_bytes(unknown)
        self.failure('STABILITY_CHANGED', 'Undo')
        self.assertEqual(self.core.read_bytes(), unknown)
        self.assertEqual(self.ini.read_bytes(), self.before_ini)
        self.assertTrue(self.backup.exists())

    def test_ambiguous_core_requires_exact_allowed_selection(self):
        other = self.game / 'winmm.dll'
        other.write_bytes(self.old_core)
        self.failure('STABILITY_CORE_AMBIGUOUS')
        self.assert_untouched()
        self.success('Install', '-Core', 'dxgi.dll')
        self.assertEqual(other.read_bytes(), self.old_core)
        self.success('Undo')

    def test_known_hash_in_unapproved_destination_is_rejected(self):
        other = self.game / 'custom.dll'
        other.write_bytes(self.old_core)
        self.failure('STABILITY_PATH', 'Install', '-Core', 'custom.dll')
        self.assertEqual(other.read_bytes(), self.old_core)
        self.assert_untouched()

    def test_core_traversal_is_rejected(self):
        outside = self.root / 'outside.dll'
        outside.write_bytes(self.old_core)
        self.failure('STABILITY_PATH', 'Install', '-Core', '../outside.dll')
        self.assertEqual(outside.read_bytes(), self.old_core)
        self.assert_untouched()

    def test_payload_traversal_unlisted_files_and_corruption_rejected(self):
        path = self.package / 'manifest.json'
        original = path.read_bytes()
        manifest = json.loads(original)
        manifest['files'][0]['path'] = '../outside.dll'
        path.write_text(json.dumps(manifest))
        self.failure('STABILITY_PAYLOAD')
        self.assert_untouched()
        path.write_bytes(original)
        extra = self.payload / 'unknown.dll'
        extra.write_bytes(pe('extra'))
        self.failure('STABILITY_PAYLOAD')
        self.assert_untouched()
        extra.unlink()
        (self.payload / 'OptiScaler.dll').write_bytes(b'corrupt')
        self.failure('STABILITY_PAYLOAD')
        self.assert_untouched()

    def test_symlink_core_backup_and_ini_are_rejected(self):
        for target in (self.core, self.ini, self.backup):
            with self.subTest(target=target.name):
                existing = target.read_bytes() if target.is_file() else None
                outside = self.root / ('external-' + target.name)
                if existing is None:
                    outside.mkdir()
                else:
                    outside.write_bytes(existing)
                    target.unlink()
                target.symlink_to(outside, target_is_directory=existing is None)
                self.failure('STABILITY_PATH')
                target.unlink()
                if existing is not None:
                    target.write_bytes(existing)
                self.assert_untouched()

    def test_mixed_exes_require_explicit_host(self):
        (self.game / 'launcher.exe').write_bytes(pe('launcher', 0x14c))
        self.failure('STABILITY_EXE')
        self.assert_untouched()
        self.success('Install', '-Exe', 'game.exe')
        self.success('Undo')

    def test_x86_updates_only_known_proxy_and_runtime_core(self):
        self.make_x86()
        host = self.game / 'OptiScaler64/OptiScalerDx9Host.exe'
        host_bytes = host.read_bytes()
        model = self.game / 'OptiScaler64/dlssnr-small.bin'
        runtime = self.game / 'OptiScaler64/MochizukiNrRuntime.dll'
        protected = (model.read_bytes(), runtime.read_bytes())
        self.success()
        self.assertEqual(self.core.read_bytes(), self.new_core)
        self.assertEqual(self.proxy.read_bytes(), self.new_proxy)
        self.assertEqual(host.read_bytes(), host_bytes)
        self.assertEqual((model.read_bytes(), runtime.read_bytes()), protected)
        self.assertEqual(self.ini.read_bytes(), self.before_ini)
        self.success()
        self.success('Undo')
        self.assert_untouched()
        self.assertEqual(self.proxy.read_bytes(), self.old_proxy)

    def test_unknown_x86_proxy_is_rejected_before_changing_core(self):
        self.make_x86()
        unknown = pe('unrecognized proxy', 0x14c)
        self.proxy.write_bytes(unknown)
        self.failure('STABILITY_PROXY')
        self.assert_untouched()
        self.assertEqual(self.proxy.read_bytes(), unknown)

    def test_x86_missing_host_or_payload_is_rejected(self):
        self.make_x86()
        host = self.game / 'OptiScaler64/OptiScalerDx9Host.exe'
        host.unlink()
        self.failure('STABILITY_HOST')
        self.assert_untouched()
        host.write_bytes(pe('host'))
        (self.payload / 'x86/dxgi.dll').unlink()
        self.make_manifest()
        self.failure('STABILITY_PROXY')
        self.assert_untouched()

    def test_x86_partial_transaction_is_recovered_without_touching_ini(self):
        self.make_x86()
        self.success()
        journal = self.journal()
        journal['status'] = 'pending'
        self.write_journal(journal)
        self.proxy.write_bytes(self.old_proxy)
        changed = self.before_ini + b'; after interruption\n'
        self.ini.write_bytes(changed)
        self.success('Recover')
        self.assertEqual(self.core.read_bytes(), self.old_core)
        self.assertEqual(self.proxy.read_bytes(), self.old_proxy)
        self.assertEqual(self.ini.read_bytes(), changed)
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.snapshot_protected(), self.protected)

    def test_undo_partial_transaction_is_recovered(self):
        self.make_x86()
        self.success()
        journal = self.journal()
        journal['status'] = 'undoing'
        self.write_journal(journal)
        self.core.write_bytes(self.old_core)
        self.success('Recover')
        self.assert_untouched()
        self.assertEqual(self.proxy.read_bytes(), self.old_proxy)

    def test_journal_destination_injection_is_rejected(self):
        self.success()
        unknown = self.game / 'unknown.dll'
        unknown.write_bytes(self.new_core)
        journal = self.journal()
        journal['files'][0]['target'] = 'unknown.dll'
        self.write_journal(journal)
        self.failure('STABILITY_JOURNAL', 'Undo')
        self.assertEqual(unknown.read_bytes(), self.new_core)
        self.assertEqual(self.core.read_bytes(), self.new_core)

    def test_journal_traversal_is_rejected(self):
        self.success()
        journal = self.journal()
        journal['files'][0]['target'] = '../outside.dll'
        self.write_journal(journal)
        self.failure('STABILITY_JOURNAL', 'Undo')
        self.assertEqual(self.core.read_bytes(), self.new_core)

    def test_modified_backup_and_unknown_backup_files_are_not_deleted(self):
        self.success()
        extra = self.backup / 'user-file.txt'
        extra.write_bytes(b'preserve')
        self.failure('STABILITY_JOURNAL', 'Undo')
        self.assertEqual(extra.read_bytes(), b'preserve')
        extra.unlink()
        (self.backup / 'core.before').write_bytes(b'bad backup')
        self.failure('STABILITY_JOURNAL', 'Undo')
        self.assertEqual(self.core.read_bytes(), self.new_core)

    def test_real_1471_install_upgrade_and_both_undos_preserve_legacy_backup(self):
        legacy = self.root / 'legacy-package'
        legacy.mkdir()
        shutil.copy2(REPO / 'packaging/anr147/installer.ps1', legacy / 'installer.ps1')
        payload = legacy / 'payload'
        provider = payload / 'Apex Neural Rendering FG/dlssg'
        provider.mkdir(parents=True)
        (payload / 'OptiScaler.dll').write_bytes(self.old_core)
        (provider / 'nvngx_dlssg.dll').write_bytes(pe('official ANR fixture'))
        (provider / 'nr_fg.ini').write_bytes(b'[Core]\nquality=balanced\n')
        baseline = pe('pre1471 baseline')
        self.core.write_bytes(baseline)
        manifest = dict(schemaVersion=1, packageId='lemmylevni-1.4.7.1-anr-b14',
                        corePath='OptiScaler.dll', providerPath='Apex Neural Rendering FG',
                        compatibleCoreSha256=[sha(baseline)],
                        files=[dict(path=p.relative_to(payload).as_posix(), sha256=sha(p.read_bytes()))
                               for p in sorted(payload.rglob('*')) if p.is_file()])
        (legacy / 'manifest.json').write_text(json.dumps(manifest))
        shutil.rmtree(self.old_backup)
        shutil.rmtree(self.game / 'custom/Apex Neural Rendering FG')
        def legacy_run(action):
            result = subprocess.run([PWSH, '-NoProfile', '-NonInteractive', '-File',
                                     str(legacy / 'installer.ps1'), '-Action', action,
                                     '-Game', str(self.game)], capture_output=True, text=True, timeout=45)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        legacy_run('Install')
        legacy_ini = self.ini.read_bytes()
        self.protected = self.snapshot_protected()
        self.before_ini = legacy_ini + b'; changed since 1471 installation\n'
        self.ini.write_bytes(self.before_ini)
        self.success()
        self.assertEqual(self.snapshot_protected(), self.protected)
        self.success('Undo')
        self.assert_untouched()
        # The legacy installer intentionally refuses changed INIs. Restore its
        # known installed INI only in this fixture to prove its backup still works.
        self.ini.write_bytes(legacy_ini)
        legacy_run('Undo')
        self.assertEqual(self.core.read_bytes(), baseline)
        self.assertFalse(self.old_backup.exists())

    def test_killed_process_between_x86_file_replacements_is_recoverable(self):
        self.make_x86()
        # A real, large PE fixture leaves an observable IO interval after the
        # core commit, without adding fault-injection hooks to production code.
        self.new_proxy += b'\0' * (64 * 1024 * 1024)
        (self.payload / 'x86/dxgi.dll').write_bytes(self.new_proxy)
        self.make_manifest(x86=True)
        process = subprocess.Popen([PWSH, '-NoProfile', '-NonInteractive', '-File', str(self.script),
                                    '-Action', 'Install', '-Game', str(self.game)],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        deadline = time.monotonic() + 30
        observed = False
        try:
            while time.monotonic() < deadline and process.poll() is None:
                if self.core.read_bytes() == self.new_core:
                    observed = True
                    process.kill()
                    break
                time.sleep(0.001)
            stdout, stderr = process.communicate(timeout=10)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()
        self.assertTrue(observed, stdout + stderr)
        self.assertEqual(self.journal()['status'], 'pending')
        self.assertEqual(self.core.read_bytes(), self.new_core)
        self.assertEqual(self.proxy.read_bytes(), self.old_proxy)
        self.success('Recover')
        self.assert_untouched()
        self.assertEqual(self.proxy.read_bytes(), self.old_proxy)

    def test_recovery_finishes_interrupted_backup_cleanup(self):
        self.success()
        journal = self.journal()
        journal['status'] = 'restored'
        self.write_journal(journal)
        self.core.write_bytes(self.old_core)
        (self.backup / 'core.before').unlink()
        self.success('Recover')
        self.assert_untouched()

    def test_killed_snapshot_preparation_does_not_block_recovery_or_install(self):
        self.make_x86()
        self.old_proxy += b'\0' * (128 * 1024 * 1024)
        self.proxy.write_bytes(self.old_proxy)
        self.make_manifest(x86=True)
        process = subprocess.Popen([PWSH, '-NoProfile', '-NonInteractive', '-File', str(self.script),
                                    '-Action', 'Install', '-Game', str(self.game)],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        deadline = time.monotonic() + 30
        interrupted = None
        try:
            while time.monotonic() < deadline and process.poll() is None:
                # Include the former final-backup location so this test catches
                # the regression against the implementation before staging.
                candidates = list(self.game.glob('.lemmylevni-1472-preparing-*')) + [self.backup]
                for directory in candidates:
                    if (directory / 'core.before').exists() and not (directory / 'journal.json').exists():
                        interrupted = directory
                        process.kill()
                        break
                if interrupted is not None:
                    break
                time.sleep(0.0005)
            stdout, stderr = process.communicate(timeout=10)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()
        self.assertIsNotNone(interrupted, stdout + stderr)
        self.assertEqual(self.core.read_bytes(), self.old_core)
        self.assertEqual(self.proxy.read_bytes(), self.old_proxy)
        # A foreign file in abandoned staging must survive recovery and a
        # complete new transaction. No recovery path owns this file.
        foreign = interrupted / 'keep-user.txt'
        foreign.write_bytes(b'preserve unknown staging contents')
        self.success('Recover')
        self.assertEqual(foreign.read_bytes(), b'preserve unknown staging contents')
        self.success()
        self.assertEqual(self.core.read_bytes(), self.new_core)
        self.assertEqual(self.proxy.read_bytes(), self.new_proxy)
        self.success('Undo')
        self.assert_untouched()
        self.assertEqual(self.proxy.read_bytes(), self.old_proxy)
        self.assertEqual(foreign.read_bytes(), b'preserve unknown staging contents')


if __name__ == '__main__':
    unittest.main(verbosity=2)
