"""Run the real PowerShell installer against disposable filesystem fixtures.

No game or GPU is executed. Tiny PE files exercise architecture/hash gates.
Use ANR_PWSH to select a PowerShell executable; otherwise the local tool is used.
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

REPO = Path(__file__).resolve().parents[1]
PWSH = os.environ.get("ANR_PWSH", str(REPO.parent / "tools/pwsh-7.4.6/pwsh"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pe(label, machine=0x8664):
    content = bytearray(256)
    content[:2] = b"MZ"
    struct.pack_into("<I", content, 0x3C, 0x80)
    content[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", content, 0x84, machine)
    return bytes(content) + label.encode()


class InstallerIntegration(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.package = self.root / "package"
        self.package.mkdir()
        self.script = self.package / "installer.ps1"
        source = REPO / "packaging/anr147/installer.ps1"
        if source.exists():
            shutil.copy2(source, self.script)
        self.game = self.root / "Oyun Çığlığı"
        self.game.mkdir()
        (self.game / "game.exe").write_bytes(pe("game"))
        self.old_core = pe("known baseline")
        self.new_core = pe("new ANR core")
        self.core = self.game / "dxgi.dll"
        self.core.write_bytes(self.old_core)
        self.ini = self.game / "OptiScaler.ini"
        self.before_ini = ("; Türkçe ayarlar\r\n[FrameGen]\r\nFGInput=auto\r\n"
                           "FGOutput=xefg\r\nFGNvngxReplacement=auto\r\n"
                           "[NR]\r\nEnabled=true\r\nModel=quality\r\n"
                           "[FSR]\r\nQuality=2\r\n[XeFG]\r\nMultiplier=4\r\n"
                           "[Libraries]\r\nOptiDllPath=auto\r\n").encode("utf-8-sig")
        self.ini.write_bytes(self.before_ini)
        self.payload = self.package / "payload"
        self.payload.mkdir()
        (self.payload / "OptiScaler.dll").write_bytes(self.new_core)
        self.provider_relative = "Apex Neural Rendering FG"
        provider = self.payload / self.provider_relative / "dlssg"
        provider.mkdir(parents=True)
        (provider / "nvngx_dlssg.dll").write_bytes(pe("official provider"))
        (provider / "nr_fg.ini").write_bytes(b"[Core]\nquality=balanced\n")
        self.backup = self.game / ".lemmylevni-anr147-backup"
        self.dest = self.game / "custom" / self.provider_relative
        self.make_manifest()

    def make_manifest(self):
        manifest = {"schemaVersion": 1, "packageId": "lemmylevni-1.4.7.1-anr-b14",
                    "corePath": "OptiScaler.dll", "providerPath": self.provider_relative,
                    "compatibleCoreSha256": [digest(self.old_core)],
                    "files": [{"path": p.relative_to(self.payload).as_posix(),
                               "sha256": digest(p.read_bytes())}
                              for p in sorted(self.payload.rglob("*")) if p.is_file()]}
        (self.package / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def run_installer(self, action="Install", *args):
        return subprocess.run([PWSH, "-NoProfile", "-NonInteractive", "-File", str(self.script),
                               "-Action", action, "-Game", str(self.game), *map(str, args)],
                              capture_output=True, text=True, timeout=45)

    def success(self, action="Install", *args):
        result = self.run_installer(action, *args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def failure(self, marker, action="Install", *args):
        result = self.run_installer(action, *args)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(marker, result.stdout + result.stderr)

    def assert_unmodified(self):
        self.assertEqual(self.core.read_bytes(), self.old_core)
        self.assertEqual(self.ini.read_bytes(), self.before_ini)
        self.assertFalse(self.dest.exists())
        self.assertFalse(self.backup.exists())

    def test_install_repeat_and_undo_preserve_exact_originals(self):
        self.success()
        self.assertEqual(self.core.read_bytes(), self.new_core)
        data = self.ini.read_bytes()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        text = data.decode("utf-8-sig")
        self.assertIn("FGInput=nvngxfg\r\nFGOutput=NoFG\r\nFGNvngxReplacement=Apex Neural Rendering FG", text)
        self.assertIn("[NR]\r\nEnabled=true\r\nModel=quality\r\n[FSR]\r\nQuality=2\r\n[XeFG]\r\nMultiplier=4", text)
        self.assertEqual((self.dest / "dlssg/nr_fg.ini").read_bytes(), b"[Core]\nquality=balanced\n")
        journal = (self.backup / "journal.json").read_bytes()
        self.success()
        self.assertEqual((self.backup / "journal.json").read_bytes(), journal)
        self.success("Undo")
        self.assert_unmodified()

    def test_changed_core_refuses_undo_without_touching_anything(self):
        self.success()
        self.core.write_bytes(pe("user new core"))
        data = self.ini.read_bytes()
        self.failure("ANR_CHANGED", "Undo")
        self.assertEqual(self.core.read_bytes(), pe("user new core"))
        self.assertEqual(self.ini.read_bytes(), data)
        self.assertTrue(self.dest.exists())

    def test_changed_ini_refuses_undo_preserving_unrelated_edits(self):
        self.success()
        changed = self.ini.read_bytes() + b"; user edit\r\n"
        self.ini.write_bytes(changed)
        self.failure("ANR_CHANGED", "Undo")
        self.assertEqual(self.ini.read_bytes(), changed)
        self.assertEqual(self.core.read_bytes(), self.new_core)

    def test_changed_provider_refuses_undo(self):
        self.success()
        (self.dest / "dlssg/nr_fg.ini").write_bytes(b"custom config")
        self.failure("ANR_CHANGED", "Undo")
        self.assertEqual((self.dest / "dlssg/nr_fg.ini").read_bytes(), b"custom config")

    def test_corrupt_payload_fails_before_mutation(self):
        (self.payload / "OptiScaler.dll").write_bytes(b"corrupt")
        self.failure("ANR_PAYLOAD")
        self.assert_unmodified()

    def test_unlisted_payload_fails_before_mutation(self):
        (self.payload / "unexpected.dll").write_bytes(b"extra")
        self.failure("ANR_PAYLOAD")
        self.assert_unmodified()

    def test_wrong_core_is_not_overwritten_even_with_matching_filename(self):
        other = pe("unrecognized core")
        self.core.write_bytes(other)
        self.failure("ANR_CORE")
        self.assertEqual(self.core.read_bytes(), other)
        self.assertFalse(self.backup.exists())

    def test_ambiguous_cores_require_explicit_choice(self):
        second = self.game / "winmm.dll"
        second.write_bytes(self.old_core)
        self.failure("ANR_CORE_AMBIGUOUS")
        self.assert_unmodified()
        self.success("Install", "-Core", self.core)
        self.assertEqual(second.read_bytes(), self.old_core)
        self.success("Undo")

    def test_x86_game_is_rejected(self):
        (self.game / "game.exe").write_bytes(pe("x86 host", 0x14C))
        self.failure("ANR_X64")
        self.assert_unmodified()

    def test_mixed_executables_require_explicit_x64_host(self):
        (self.game / "launcher.exe").write_bytes(pe("x86 launcher", 0x14C))
        self.failure("ANR_X64")
        self.success("Install", "-Exe", self.game / "game.exe")
        self.success("Undo")

    def test_unowned_provider_is_not_overwritten(self):
        self.dest.mkdir(parents=True)
        (self.dest / "mine.txt").write_bytes(b"keep")
        self.failure("ANR_UNOWNED")
        self.assertEqual((self.dest / "mine.txt").read_bytes(), b"keep")
        self.assertEqual(self.core.read_bytes(), self.old_core)
        self.assertFalse(self.backup.exists())

    def test_duplicate_framegen_sections_are_rejected(self):
        self.before_ini += b"[FrameGen]\r\nFGInput=fsrfg\r\n"
        self.ini.write_bytes(self.before_ini)
        self.failure("ANR_INI_DUPLICATE")
        self.assert_unmodified()

    def test_duplicate_target_key_is_rejected(self):
        self.before_ini = self.before_ini.replace(b"FGInput=auto", b"FGInput=auto\r\nFGInput=fsrfg")
        self.ini.write_bytes(self.before_ini)
        self.failure("ANR_INI_DUPLICATE")
        self.assert_unmodified()

    def test_missing_framegen_section_is_added_once(self):
        self.before_ini = b"[NR]\nEnabled=true\n"
        self.ini.write_bytes(self.before_ini)
        self.success()
        text = self.ini.read_text()
        self.assertEqual(text.count("[FrameGen]"), 1)
        self.assertIn("FGOutput=NoFG", text)
        self.success("Undo")
        self.assert_unmodified()

    def test_main_directory_obeys_scoped_optidllpath(self):
        self.before_ini = self.before_ini.replace(b"[NR]", b"[NR]\r\nOptiDllPath=wrong").replace(b"[Libraries]\r\nOptiDllPath=auto", b"[Libraries]\r\nOptiDllPath=mods")
        self.ini.write_bytes(self.before_ini)
        (self.game / "mods").mkdir()
        self.dest = self.game / "mods/custom" / self.provider_relative
        self.success()
        self.assertTrue(self.dest.exists())
        self.assertFalse((self.game / "wrong").exists())
        self.success("Undo")
        self.assert_unmodified()

    def test_nested_core_is_rejected_when_active_ini_would_differ(self):
        sub = self.game / "OptiScaler"
        sub.mkdir()
        self.core.unlink()
        self.core = sub / "OptiScaler.dll"
        self.core.write_bytes(self.old_core)
        self.dest = sub / "custom" / self.provider_relative
        self.failure("ANR_CORE_CONFIG")
        self.failure("ANR_CORE_CONFIG", "Install", "-Core", self.core)
        self.assert_unmodified()

    def test_optiscaler_subfolder_default_provider_with_root_core(self):
        sub = self.game / "OptiScaler"
        sub.mkdir()
        self.dest = sub / "custom" / self.provider_relative
        self.success()
        self.assertTrue(self.dest.exists())
        self.success("Undo")
        self.assert_unmodified()

    def test_pending_install_is_recovered_from_verified_backups(self):
        self.success()
        path = self.backup / "journal.json"
        journal = json.loads(path.read_text(encoding="utf-8-sig"))
        journal["status"] = "pending"
        path.write_text(json.dumps(journal), encoding="utf-8")
        (self.dest / "dlssg/nr_fg.ini").unlink()
        self.success("Recover")
        self.assert_unmodified()

    def test_manifest_path_traversal_is_rejected(self):
        path = self.package / "manifest.json"
        manifest = json.loads(path.read_text())
        manifest["files"][0]["path"] = "../outside.dll"
        path.write_text(json.dumps(manifest))
        self.failure("ANR_PAYLOAD")
        self.assert_unmodified()

    def test_missing_manifest_fields_fail_before_mutation(self):
        (self.package / "manifest.json").write_text('{"schemaVersion": 1}')
        self.failure("ANR_PAYLOAD")
        self.assert_unmodified()

    def test_repeat_refuses_different_provider_package(self):
        self.success()
        (self.payload / self.provider_relative / "dlssg/nr_fg.ini").write_bytes(b"different package")
        self.make_manifest()
        self.failure("ANR_PACKAGE_CHANGED")
        self.assertEqual((self.dest / "dlssg/nr_fg.ini").read_bytes(), b"[Core]\nquality=balanced\n")
        self.success("Undo")

    def test_failed_commit_rolls_back_and_removes_pending_journal(self):
        obstacle = self.game / "custom"
        obstacle.write_bytes(b"user file, not a directory")
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("ANR_RECOVERY_REQUIRED", result.stdout + result.stderr)
        self.assertEqual(obstacle.read_bytes(), b"user file, not a directory")
        self.assert_unmodified()

    def test_corrupt_backup_is_not_used_for_undo(self):
        self.success()
        (self.backup / "core.before").write_bytes(b"bad backup")
        self.failure("ANR_JOURNAL", "Undo")
        self.assertEqual(self.core.read_bytes(), self.new_core)
        self.assertTrue(self.dest.exists())

    def test_utf16_ini_encoding_and_bytes_survive_undo(self):
        self.before_ini = self.before_ini.decode("utf-8-sig").encode("utf-16")
        self.ini.write_bytes(self.before_ini)
        self.success()
        self.assertIn("FGOutput=NoFG", self.ini.read_bytes().decode("utf-16"))
        self.success("Undo")
        self.assert_unmodified()

    def test_x86_known_core_cannot_bypass_architecture_check(self):
        self.old_core = pe("known x86 core", 0x14C)
        self.core.write_bytes(self.old_core)
        self.make_manifest()
        self.failure("ANR_X64")
        self.assert_unmodified()

    def test_symlink_core_is_not_followed(self):
        target = self.root / "other.dll"
        target.write_bytes(self.old_core)
        self.core.unlink()
        self.core.symlink_to(target)
        self.failure("ANR_PATH")
        self.assertEqual(target.read_bytes(), self.old_core)
        self.assertFalse(self.backup.exists())

    def test_runtime_log_and_unknown_user_file_survive_undo(self):
        self.success()
        log = self.dest / "dlssg/nr_fg-session.log"
        log.write_bytes(b"runtime output")
        user = self.dest / "notes.txt"
        user.write_bytes(b"user notes")
        self.success("Undo")
        self.assertEqual(self.core.read_bytes(), self.old_core)
        self.assertEqual(self.ini.read_bytes(), self.before_ini)
        self.assertEqual(log.read_bytes(), b"runtime output")
        self.assertEqual(user.read_bytes(), b"user notes")
        self.assertFalse((self.dest / "dlssg/nvngx_dlssg.dll").exists())
        self.assertFalse(self.backup.exists())

    def test_external_framegen_conflict_is_rejected_without_changing_it(self):
        self.before_ini = self.before_ini.replace(b"[FrameGen]", b"[FrameGen]\r\nExternal=true")
        self.ini.write_bytes(self.before_ini)
        self.failure("ANR_CONFIG_CONFLICT")
        self.assert_unmodified()

    def test_forced_xell_conflict_is_rejected_without_changing_it(self):
        self.before_ini += b"[fakenvapi]\r\nForceXeLL=true\r\n"
        self.ini.write_bytes(self.before_ini)
        self.failure("ANR_CONFIG_CONFLICT")
        self.assert_unmodified()

    def test_recovery_cleans_only_transaction_owned_atomic_temporary_files(self):
        self.success()
        path = self.backup / "journal.json"
        journal = json.loads(path.read_text(encoding="utf-8-sig"))
        self.assertIn("transactionId", journal, "Interrupted atomic writes need journal-owned temporary paths")
        journal["status"] = "pending"
        path.write_text(json.dumps(journal), encoding="utf-8")
        targets = [self.core, self.ini, path, self.dest / "dlssg/nvngx_dlssg.dll"]
        leftovers = [Path(str(target) + ".anr-tmp-" + journal["transactionId"]) for target in targets]
        for temporary in leftovers:
            temporary.write_bytes(b"interrupted partial write")
        self.success("Recover")
        self.assert_unmodified()
        for temporary in leftovers:
            self.assertFalse(temporary.exists())
        self.success()
        self.success("Undo")

    def test_nested_executable_is_rejected_when_provider_auto_path_would_differ(self):
        sub = self.game / "bin"
        sub.mkdir()
        host = sub / "game.exe"
        (self.game / "game.exe").rename(host)
        self.failure("ANR_EXE_CONFIG", "Install", "-Exe", host)
        self.assert_unmodified()

    def test_missing_configured_library_directory_uses_runtime_game_fallback(self):
        self.before_ini = self.before_ini.replace(b"OptiDllPath=auto", b"OptiDllPath=missing-mods")
        self.ini.write_bytes(self.before_ini)
        self.success()
        self.assertTrue(self.dest.exists())
        self.assertFalse((self.game / "missing-mods").exists())
        self.success("Undo")
        self.assert_unmodified()

    def test_nr_overlay_settings_and_existing_provider_dlls_survive_install_and_undo(self):
        self.before_ini += (b"[Menu]\r\nOverlayMenu=true\r\nFpsOverlayType=2\r\n"
                            b"FpsOverlayShowRatio=true\r\nFpsOverlayAlpha=0.75\r\n"
                            b"[NRPersonalSettings]\r\nExposure=0.85\r\nModelPath=NR/model.bin\r\n")
        self.ini.write_bytes(self.before_ini)
        providers = {
            "nvngx_dlss.dll": pe("existing NR provider"),
            "amd_fidelityfx_dx12.dll": pe("existing FSR provider"),
            "libxess_fg.dll": pe("existing XeFG provider"),
            "custom/Existing provider/dlssg/nvngx_dlssg.dll": pe("existing custom provider"),
        }
        for relative, data in providers.items():
            target = self.game / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        self.success()
        expected = (self.before_ini.replace(b"FGInput=auto", b"FGInput=nvngxfg")
                    .replace(b"FGOutput=xefg", b"FGOutput=NoFG")
                    .replace(b"FGNvngxReplacement=auto", b"FGNvngxReplacement=Apex Neural Rendering FG"))
        self.assertEqual(self.ini.read_bytes(), expected)
        for relative, data in providers.items():
            self.assertEqual((self.game / relative).read_bytes(), data)
        self.success("Undo")
        self.assert_unmodified()
        for relative, data in providers.items():
            self.assertEqual((self.game / relative).read_bytes(), data)

    def test_previous_package_journal_remains_recoverable_after_version_rename(self):
        self.success()
        path = self.backup / "journal.json"
        journal = json.loads(path.read_text(encoding="utf-8-sig"))
        journal["packageId"] = "lemmylevni-1.4.7-anr-b14"
        journal["status"] = "pending"
        path.write_text(json.dumps(journal), encoding="utf-8")
        self.success("Recover")
        self.assert_unmodified()


if __name__ == "__main__":
    unittest.main()
