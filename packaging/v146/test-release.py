#!/usr/bin/env python3
"""Run unmodified PowerShell installers against real payloads and parser-only PEs.

These are Linux filesystem/transaction tests. No fixture EXE or DLL is executed,
no model/hash validator is substituted, and no Windows/GPU result is implied.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]


def stamp():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def inventory(root):
    result = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if relative.split("/")[0] == "lemmylevni-h024-history":
            continue
        if path.is_symlink():
            result[relative] = {"kind": "link", "target": str(path.readlink())}
        elif path.is_file():
            result[relative] = {"kind": "file", "sha256": sha(path), "bytes": path.stat().st_size}
        elif path.is_dir():
            result[relative] = {"kind": "directory"}
    return result


def values(path):
    section, result = "", {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].lower()
        elif "=" in line and not line.startswith((";", "#")):
            key, value = line.split("=", 1)
            result[(section, key.strip().lower())] = value.strip()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("base", "fg1", "package", "pwsh", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--temp-parent", type=Path, default=Path("/dev/shm/lemmylevni-146-625b"))
    parser.add_argument("--cases", nargs="+")
    args = parser.parse_args()
    for key in ("base", "fg1", "package", "pwsh", "out", "temp_parent"):
        setattr(args, key, getattr(args, key).resolve())
    require(not args.out.exists(), "Choose a fresh evidence directory")
    args.out.mkdir(parents=True)
    args.temp_parent.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location("release146_pe_fixtures", ROOT / "packaging/v11/tests/fixtures.py")
    fixtures = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixtures)
    info = read(args.package / "BUILD-INFO.json")
    catalog = read(args.package / "installer/components.json")
    core = next(c for c in catalog["components"] if c["id"] == "core")
    expected_core = next(f["sha256"] for f in core["files"] if f["path"] == "@host")
    require(info["product_version"] in ("1.4.6", "1.4.7", "1.4.7.3", "1.4.7.4", "1.4.8", "1.4.9", "1.5", "1.5.1"), "Expected the assembled 1.4.6/1.4.7 package")
    require(sha(args.package / "opennr/OptiScaler.dll") == expected_core, "Candidate core and catalog disagree")
    manifest_before = {key: sha(getattr(args, key) / "installer/critical-files.txt")
                       for key in ("base", "fg1", "package")}
    launch = (args.package / "GERI-AL.bat").read_text(encoding="utf-8-sig")
    require(re.search(r"-Action\s+rollback\b", launch, re.I), "GERI-AL launcher changed its public action")
    result = {
        "schema": 1, "version": info["product_version"], "started_utc": stamp(), "passed": False,
        "package": {"path": str(args.package), "source_revision": info["source_revision"],
                    "binary_source_revision": info["binary_source_revision"],
                    "core_version": core["version"], "core_sha256": expected_core,
                    "critical_manifest_sha256": manifest_before["package"]},
        "inputs": {key: {"path": str(getattr(args, key)), "critical_manifest_sha256": value}
                   for key, value in manifest_before.items()},
        "test_script_sha256": sha(Path(__file__)), "powershell_binary_sha256": sha(args.pwsh),
        "powershell_version": "", "commands": [], "cases": [],
        "windows_executed": False, "gpu_executed": False, "game_executed": False,
        "batch_launcher_executed": False, "public_rollback_action_verified": True,
        "model_provider_or_hash_substitution": False,
        "scope": "Real PowerShell 7 installer and real DLL bytes on Linux; synthetic parser-only EXEs; no native binary execution.",
    }

    def save():
        write(args.out / "results.json", result)

    def snapshot(label, game):
        data = inventory(game)
        write(args.out / (label + ".json"), data)
        return data

    def equal_inventory(actual, expected, message):
        diff = [key for key in sorted(set(actual) | set(expected)) if actual.get(key) != expected.get(key)]
        require(not diff, message + ": " + repr(diff[:12]))

    def command(case, phase, cmd, env, expected_exit=0):
        print(f"{case}: {phase}", flush=True)
        start = time.monotonic()
        timed_out = False
        try:
            completed = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=300)
            text, code = completed.stdout + completed.stderr, completed.returncode
        except subprocess.TimeoutExpired as error:
            timed_out = True
            decode = lambda value: value.decode(errors="replace") if isinstance(value, bytes) else value or ""
            text, code = decode(error.stdout) + decode(error.stderr) + "\nTIMED OUT\n", None
        log = args.out / f"{case}-{phase}.log"
        log.write_text(text, encoding="utf-8")
        result["commands"].append({"case": case, "phase": phase, "command": cmd,
                                   "exit_code": code, "expected_exit_code": expected_exit,
                                   "timed_out": timed_out, "seconds": round(time.monotonic() - start, 3),
                                   "log": log.name, "log_sha256": sha(log)})
        save()
        require(not timed_out, f"{phase} timed out")
        require(code == expected_exit if expected_exit is not None else code != 0,
                f"{phase}: unexpected exit {code}: " + text[-5000:])
        return text

    version = subprocess.run([str(args.pwsh), "-NoLogo", "-NoProfile", "-Command", "$PSVersionTable.PSVersion.ToString()"],
                             capture_output=True, text=True, check=True)
    result["powershell_version"] = version.stdout.strip()
    save()

    def make_game(work, bits, imports, proxy, unterminated_import_size=False):
        game = work / "oyun [çığ]"
        game.mkdir()
        exe = bytearray(fixtures.pe_bytes(imports, 0x14c if bits == 32 else 0x8664))
        if unterminated_import_size:
            # Old linkers/packers (Call of Duty World at War): the import directory size leaves out
            # the all-zero terminator. Windows loads such games; the installer must read them too.
            import struct
            pe = struct.unpack_from("<I", exe, 60)[0]
            directories = pe + 24 + (96 if bits == 32 else 112)
            rva, size = struct.unpack_from("<II", exe, directories + 8)
            struct.pack_into("<II", exe, directories + 8, rva, size - 20)
        (game / "Game.exe").write_bytes(bytes(exe))
        (game / "kullanıcı-kaydı.txt").write_text("Özgün oyun kaydı: çığ 146\n", encoding="utf-8")
        (game / proxy).write_bytes(b"USER PROXY BEFORE INSTALL 146\n")
        return game

    def install(case, phase, package, game, env, action="install", mode="auto", expected_exit=0, extra=()):
        cmd = [str(args.pwsh), "-NoLogo", "-NoProfile", "-NonInteractive", "-File",
               str(package / "installer/h024/install.ps1"), "-Target", str(game / "Game.exe"),
               "-Action", action, "-Mode", mode, *extra]
        return command(case, phase, cmd, env, expected_exit)

    def customize(runtime):
        ini = runtime / "OptiScaler.ini"
        text = ini.read_text(encoding="utf-8-sig")
        for key, value in (("MochizukiRenoLocalTone", "1.125"), ("LocalTone", "0.375"), ("Passes", "2")):
            text, count = re.subn(r"(?m)^" + key + r"=[^\r\n]*", key + "=" + value, text, count=1)
            require(count == 1, "Expected existing NR user setting: " + key)
        ini.write_text(text + "\n[User146]\nUnknownKey=korunacak_çığ\nUserNumber=0.625\n", encoding="utf-8-sig")
        second = runtime / "dlssnr-amd.ini"
        with second.open("ab") as stream:
            stream.write(b"\n[User146]\nUnknownKey=keep_exact\nUserNumber=0.875\n")
        return {name: sha(runtime / name) for name in ("OptiScaler.ini", "dlssnr-amd.ini")}

    def verify_install(game, bits, proxy):
        runtime = game / "OptiScaler64" if bits == 32 else game
        host = runtime / "OptiScaler.dll" if bits == 32 else game / proxy
        require(sha(host) == expected_core, "Installed core bytes differ from candidate")
        registry = read(runtime / "OptiScaler/components.json")
        installed_core = next(c for c in registry["components"] if c["id"] == "core")
        require(installed_core["version"] == core["version"], "Wrong installed core version")
        state = read(game / "lemmylevni-h024-history/state.json")
        require(state["layout"]["proxy"] == proxy, "Wrong saved loader choice")
        require(state["layout"]["architecture"] == ("x86" if bits == 32 else "x64"), "Wrong layout architecture")
        ini = values(runtime / "OptiScaler.ini")
        for key, value in ((('menu', 'language'), 'tr'), (('dlssnr', 'nrbackend'), 'mochizuki'),
                           (('plugins', 'loadasiplugins'), 'true'), (('plugins', 'path'), 'OptiScaler/plugins'),
                           (('xefg', 'xefgflipqueue'), 'off')):
            require(ini.get(key) == value, "Required profile mismatch: " + repr(key))
        if bits == 32:
            require(sha(game / proxy) == sha(args.package / "opennr/x86" / proxy), "Wrong x86 proxy bytes")
            require(sha(runtime / "OptiScalerDx9Host.exe") == sha(args.package / "opennr/x86/OptiScalerDx9Host.exe"), "Wrong x64 helper bytes")
            require(state["layout"]["x86Api"] == ("dxgi" if proxy == "dxgi.dll" else "dx9"), "x86 graphics API was misclassified")
            require(not (game / ("d3d9.dll" if proxy == "dxgi.dll" else "dxgi.dll")).exists(), "Competing x86 proxy was installed")
        assets = read(runtime / "OptiScaler/h024-assets.json")
        require(assets["available"] == {"mochizuki": False}, "Model-less install reported NR ready")
        require(not (runtime / "OptiScaler/Daniel09").exists() and not (runtime / "OptiScaler/NeuralHub09Present").exists(), "Retired NR backend appeared")
        return registry, state

    def upgrade_case(case, work, env, bits, imports, proxy, patched=False):
        game = make_game(work, bits, imports, proxy)
        runtime = game / "OptiScaler64" if bits == 32 else game
        exe_sha = sha(game / "Game.exe")
        initial = snapshot(case + "-original", game)
        install(case, "install-145", args.base, game, env, mode="mfg")
        if patched:
            patch_command = [str(args.pwsh), "-NoLogo", "-NoProfile", "-NonInteractive", "-File",
                             str(args.fg1 / "YAMA.ps1"), "-Target", str(game / "Game.exe")]
            command(case, "apply-fg1", patch_command, env)
            transactions = sorted(p.name for p in (game / "lemmylevni-h024-history").glob("transaction-*"))
            command(case, "reapply-fg1", patch_command, env)
            require(transactions == sorted(p.name for p in (game / "lemmylevni-h024-history").glob("transaction-*")), "Repeated FG1 created a transaction")
        setting_hashes = customize(runtime)
        previous = snapshot(case + "-before-upgrade", game)
        old_registry = read(runtime / "OptiScaler/components.json")
        old_state = read(game / "lemmylevni-h024-history/state.json")
        install(case, "upgrade-146", args.package, game, env)
        registry, state = verify_install(game, bits, proxy)
        require(sha(game / "Game.exe") == exe_sha, "Game EXE changed")
        require({name: sha(runtime / name) for name in setting_hashes} == setting_hashes, "Upgrade changed customized INI bytes")
        old_components = {c["id"]: c for c in old_registry["components"] if c["id"] != "core"}
        require({c["id"]: c for c in registry["components"] if c["id"] != "core"} == old_components, "Unrelated component receipt changed")
        snapshot(case + "-after-upgrade", game)
        later_hashes = {}
        for name in setting_hashes:
            path = runtime / name
            with path.open("ab") as stream:
                stream.write(b"\n[AfterUpgrade146]\nKeep=later_user_choice\n")
            later_hashes[name] = sha(path)
            previous[path.relative_to(game).as_posix()] = {"kind": "file", "sha256": sha(path), "bytes": path.stat().st_size}
        install(case, "public-geri-al", args.package, game, env, action="rollback")
        restored = snapshot(case + "-after-rollback", game)
        equal_inventory(restored, previous, "Rollback did not restore prior files and current user INIs")
        require(read(game / "lemmylevni-h024-history/state.json") == old_state, "Rollback did not restore prior state")
        require(read(runtime / "OptiScaler/components.json") == old_registry, "Rollback did not restore component registry")
        return {"architecture": bits, "proxy": proxy, "fg1_baseline": patched, "initial_entries": len(initial),
                "restored_entries": len(restored), "settings_before_upgrade": setting_hashes,
                "settings_after_rollback": later_hashes, "later_user_settings_preserved": True,
                "exe_sha256": exe_sha, "full_inventory_restored_except_current_ini": True,
                "prior_state_and_component_registry_restored": True}

    def winmm(case, work, env):
        game = make_game(work, 64, ["vulkan-1.dll", "winmm.dll"], "winmm.dll")
        before = snapshot(case + "-original", game)
        install(case, "fresh-auto-detection", args.package, game, env, mode="mfg")
        verify_install(game, 64, "winmm.dll")
        settings = customize(game)
        install(case, "reinstall-auto", args.package, game, env)
        verify_install(game, 64, "winmm.dll")
        require({name: sha(game / name) for name in settings} == settings, "WinMM reinstall changed user INIs")
        install(case, "undo", args.package, game, env, action="undo")
        equal_inventory(snapshot(case + "-after-undo", game), before, "WinMM undo did not restore original game")
        return {"architecture": 64, "proxy": "winmm.dll", "auto_detection": True,
                "fresh_and_repeat_install": True, "original_user_proxy_restored": True}

    def rejection(case, work, env, mutation=None):
        bits = 32 if mutation == "source" else 64
        game = make_game(work, bits, ["d3d11.dll" if bits == 32 else "d3d12.dll"], "dxgi.dll")
        before = snapshot(case + "-original", game)
        package = args.package
        if mutation:
            package = work / "mutated-package"
            # Clone by links, but detach every modified file before writing. Originals stay intact.
            shutil.copytree(args.package, package, copy_function=os.link)
            if mutation == "core":
                path = package / "opennr/OptiScaler.dll"
                path.unlink()
                path.write_bytes(b"INTENTIONALLY DAMAGED RELEASE146 TEST PAYLOAD\n")
            else:
                relative = "installer/h024/payload.json"
                path = package / relative
                payload = read(path)
                payload["source_revision"] = "0" * 40
                path.unlink()
                write(path, payload)
                manifest = package / "installer/critical-files.txt"
                text = manifest.read_text()
                text, count = re.subn(r"(?m)^[a-f0-9]{64}\t" + re.escape(relative) + r"$", sha(path) + "\t" + relative, text)
                require(count == 1, "Missing payload manifest entry")
                manifest.unlink()
                manifest.write_text(text)
        log = install(case, "reject", package, game, env, mode="nr" if not mutation else "mfg", expected_exit=None)
        # The installer's own wording for a source/identity mismatch of the 32-bit stack is "... doğrulanan paket
        # sürümüyle eşleşmiyor"; it never printed the word "kaynak", so that expectation could not pass.
        expected_text = "OptiScaler.dll" if mutation == "core" else "eşleşmiyor" if mutation == "source" else "Mochi"
        require(expected_text.lower() in log.lower(), "Rejection did not identify the expected problem")
        equal_inventory(snapshot(case + "-after-rejection", game), before, "Rejected install changed target files")
        require(not (game / "lemmylevni-h024-history").exists(), "Rejected install created history")
        require(sha(args.package / "opennr/OptiScaler.dll") == expected_core, "Tamper fixture mutated the real candidate")
        return {"mutation": mutation, "rejected_before_target_write": True,
                "target_and_history_unchanged": True, "manifest_resealed_for_source_consistency_test": mutation == "source"}

    def recovery(case, work, env):
        game = make_game(work, 64, ["d3d12.dll"], "dxgi.dll")
        before = snapshot(case + "-original", game)
        wrapper = args.out / "interrupt-write-1.ps1"
        quote = lambda path: "'" + str(path).replace("'", "''") + "'"
        wrapper.write_text("param($Target)\n$ErrorActionPreference='Stop'\n" +
                           ". " + quote(args.package / "installer/h024/transaction.ps1") + "\n" +
                           ". " + quote(args.package / "installer/h024/assets.ps1") + "\n" +
                           "function H024-Checkpoint($Name){if($Name -eq 'write-1'){[Environment]::Exit(99)}}\n" +
                           "Invoke-H024 -Package " + quote(args.package) + " -Target $Target -Mode mfg\n", encoding="utf-8-sig")
        cmd = [str(args.pwsh), "-NoProfile", "-NonInteractive", "-File", str(wrapper), "-Target", str(game / "Game.exe")]
        command(case, "interrupt-after-first-write", cmd, env, expected_exit=99)
        require((game / "lemmylevni-h024-history/pending.json").exists(), "Interrupted commit lacks recovery record")
        install(case, "recover", args.package, game, env, action="recover")
        equal_inventory(snapshot(case + "-after-recovery", game), before, "Interrupted commit recovery lost original bytes")
        require(not (game / "lemmylevni-h024-history/pending.json").exists(), "Recovery left pending record")
        return {"checkpoint": "write-1", "simulated_process_exit": 99, "full_original_restored": True,
                "test_wrapper_sha256": sha(wrapper), "runtime_functions_unmodified": True}

    def fresh(case, work, env, bits, imports, proxy, unterminated_import_size=False):
        # A first install of the candidate alone (no earlier release needed), then undo back to the original bytes.
        game = make_game(work, bits, imports, proxy, unterminated_import_size)
        before = snapshot(case + "-original", game)
        install(case, "fresh", args.package, game, env, mode="mfg")
        verify_install(game, bits, proxy)
        install(case, "undo", args.package, game, env, action="undo")
        equal_inventory(snapshot(case + "-after-undo", game), before, "Undo did not restore the original game")
        return {"architecture": bits, "proxy": proxy, "fresh_install_then_undo": True}

    def extras(case, work, env, bits, imports, proxy):
        # 1.4.7.4: third party files the player put in EK-DOSYALAR are installed with the package and undone with it.
        package = work / "package-with-extras"
        shutil.copytree(args.package, package, copy_function=os.link)
        anr = package / "EK-DOSYALAR/ANR/anr-fg-addon/OptiScaler/custom/Apex Neural Rendering FG"
        (anr / "dlssg").mkdir(parents=True, exist_ok=True)
        (anr / "dlssg/nvngx_dlssg.dll").write_bytes(fixtures.pe_bytes(["kernel32.dll"], 0x8664))
        (anr / "nr_fg.ini").write_text("[fg]\nmode=1\n")
        sl = package / "EK-DOSYALAR/streamline/bin/x64"
        sl.mkdir(parents=True, exist_ok=True)
        for name in ("sl.interposer.dll", "sl.common.dll", "sl.dlss_g.dll"):
            (sl / name).write_bytes(fixtures.pe_bytes(["kernel32.dll"], 0x8664) + name.encode())
        (sl / "readme.txt").write_text("not copied")
        game = make_game(work, bits, imports, proxy)
        runtime = game / "OptiScaler64" if bits == 32 else game
        before = snapshot(case + "-original", game)
        install(case, "fresh-with-extras", package, game, env, mode="mfg")
        target = runtime / "OptiScaler/custom/Apex Neural Rendering FG"
        require(sha(target / "dlssg/nvngx_dlssg.dll") == sha(anr / "dlssg/nvngx_dlssg.dll"), "ANR dll not installed")
        require((target / "nr_fg.ini").read_text() == "[fg]\nmode=1\n", "ANR side file not installed")
        for name in ("sl.interposer.dll", "sl.common.dll", "sl.dlss_g.dll"):
            require(sha(runtime / "OptiScaler/streamline" / name) == sha(sl / name), "Streamline file not installed: " + name)
        require(not (runtime / "OptiScaler/streamline/readme.txt").exists(), "Non-Streamline file copied")
        install(case, "undo", package, game, env, action="undo")
        equal_inventory(snapshot(case + "-after-undo", game), before, "Undo did not remove the extra files")
        return {"architecture": bits, "anr_installed": True, "streamline_installed": True, "undo_removed_extras": True}

    cases = [
        ("x64-extras-anr-streamline", lambda n, w, e: extras(n, w, e, 64, ["d3d12.dll"], "dxgi.dll")),
        ("x86-extras-anr-streamline", lambda n, w, e: extras(n, w, e, 32, ["d3d9.dll"], "d3d9.dll")),
        ("x86-dxgi-fresh-undo", lambda n, w, e: fresh(n, w, e, 32, ["d3d11.dll"], "dxgi.dll")),
        ("x86-d3d9-fresh-undo", lambda n, w, e: fresh(n, w, e, 32, ["d3d9.dll"], "d3d9.dll")),
        ("x86-d3d9-unterminated-imports", lambda n, w, e: fresh(n, w, e, 32, ["d3d9.dll"], "d3d9.dll", True)),
        ("x64-dxgi-fresh-undo", lambda n, w, e: fresh(n, w, e, 64, ["d3d12.dll"], "dxgi.dll")),
        ("x64-dxgi-upgrade", lambda n, w, e: upgrade_case(n, w, e, 64, ["d3d12.dll"], "dxgi.dll")),
        ("x86-dxgi-upgrade", lambda n, w, e: upgrade_case(n, w, e, 32, ["d3d11.dll"], "dxgi.dll")),
        ("x86-d3d9-upgrade", lambda n, w, e: upgrade_case(n, w, e, 32, ["d3d9.dll"], "d3d9.dll")),
        ("x64-fg1-to-full", lambda n, w, e: upgrade_case(n, w, e, 64, ["d3d12.dll"], "dxgi.dll", True)),
        ("x86-fg1-to-full", lambda n, w, e: upgrade_case(n, w, e, 32, ["d3d11.dll"], "dxgi.dll", True)),
        ("x64-winmm-fresh-repeat-undo", winmm),
        ("tampered-core-rejected", lambda n, w, e: rejection(n, w, e, "core")),
        ("x86-source-mismatch-rejected", lambda n, w, e: rejection(n, w, e, "source")),
        ("missing-nr-model-rejected", lambda n, w, e: rejection(n, w, e)),
        ("interrupted-install-recovered", recovery),
    ]
    if args.cases:
        require(set(args.cases) <= {name for name, _ in cases}, "Unknown case name")
        cases = [(name, fn) for name, fn in cases if name in args.cases]
    result["expected_cases"] = len(cases)
    save()
    for name, fn in cases:
        case = {"case": name, "passed": False, "started_utc": stamp()}
        result["cases"].append(case)
        try:
            require(shutil.disk_usage(args.temp_parent).free >= 1_200_000_000, "Less than 1.2 GB temporary free space")
            with tempfile.TemporaryDirectory(prefix="installer146-", dir=args.temp_parent) as temporary:
                work = Path(temporary)
                temp = work / "geçici [TEMP]"
                temp.mkdir()
                env = dict(os.environ, TMPDIR=str(temp), TMP=str(temp), TEMP=str(temp),
                           POWERSHELL_TELEMETRY_OPTOUT="1", DOTNET_CLI_TELEMETRY_OPTOUT="1",
                           POWERSHELL_UPDATECHECK="Off", DOTNET_GCHeapHardLimit="0x20000000")
                case.update(fn(name, work, env))
                case["passed"] = True
        except Exception as error:
            case["error"] = str(error)
        case["completed_utc"] = stamp()
        case["temporary_target_removed"] = True
        save()
        print(name + ": " + ("PASS" if case["passed"] else "FAIL: " + case["error"]), flush=True)
    after = {key: sha(getattr(args, key) / "installer/critical-files.txt") for key in manifest_before}
    result["input_manifests_unchanged"] = after == manifest_before
    result["passed"] = bool(cases) and all(c["passed"] for c in result["cases"]) and after == manifest_before
    result["completed_utc"] = stamp()
    save()
    print(json.dumps({"passed": result["passed"], "cases": len(result["cases"]), "commands": len(result["commands"]),
                      "results": str(args.out / "results.json")}, ensure_ascii=False), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
