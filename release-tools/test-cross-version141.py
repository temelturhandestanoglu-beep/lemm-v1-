#!/usr/bin/env python3
"""Two real-package upgrade/GERI-AL filesystem cases; no Windows/game/GPU execution."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tempfile
import time
import zipfile

HERE = Path(__file__).resolve().parent
BASE_SHA256 = "f4d7a2c4659bdafa533a8444133f5280977ba56241aa159d88c6ecba04d3de7a"
BASE_REVISION = "715a1d4b574fa1b2feb14a74dda4a3bddb13c8bd"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE / "source")
    parser.add_argument("--package", type=Path, default=Path("/dev/shm/lemmylevni141/package"))
    parser.add_argument("--base-zip", type=Path, default=Path("/workspace/scratch/65873b36bd31/deliverables/Lemmylevni-1.4.0-Tam-Paket.zip"))
    parser.add_argument("--pwsh", type=Path, default=Path("/workspace/scratch/0aa2c49f72cb/work136/toolchain/pwsh-7.4.6/pwsh"))
    parser.add_argument("--output", type=Path, default=HERE / "evidence/cross-version")
    parser.add_argument("--temp-parent", type=Path, default=Path("/dev/shm"))
    parser.add_argument("--minimum-free-bytes", type=int, default=2_500_000_000)
    args = parser.parse_args()
    for name in ("source", "package", "base_zip", "pwsh", "output", "temp_parent"):
        setattr(args, name, getattr(args, name).resolve())
    fs = load("cross141_filesystem", args.source / "packaging/v11/tests/filesystem.py")
    pe = load("cross141_pe", args.source / "packaging/v11/tests/fixtures.py")
    fs.require(not args.output.exists(), "Choose a fresh evidence output directory")
    fs.require(fs.sha(args.base_zip) == BASE_SHA256, "1.4.0 baseline ZIP SHA-256 mismatch")
    new_info = json.loads((args.package / "BUILD-INFO.json").read_text())
    fs.require(new_info["product_version"] == "1.4.1", "New package is not assembled 1.4.1")
    new_manifest_sha = fs.sha(args.package / "installer/critical-files.txt")
    launcher = (args.package / "GERI-AL.bat").read_text(encoding="utf-8-sig")
    rollback_match = re.search(r"-Action\s+(\w+)", launcher, re.I)
    fs.require(rollback_match and rollback_match.group(1).lower() == "rollback", "Unexpected public GERI-AL action")
    action = rollback_match.group(1).lower()
    args.output.mkdir(parents=True)
    result = {"schema": 1, "started_utc": datetime.now(timezone.utc).isoformat(), "passed": False,
        "expected_cases": 2, "cases": [], "commands": [],
        "baseline": {"zip": str(args.base_zip), "bytes": args.base_zip.stat().st_size,
                     "sha256": BASE_SHA256, "source_revision": BASE_REVISION},
        "new_package": {"path": str(args.package), "source_revision": new_info["source_revision"],
                        "binary_source_revision": new_info["binary_source_revision"],
                        "critical_manifest_sha256": new_manifest_sha},
        "public_undo": {"launcher": "GERI-AL.bat", "launcher_sha256": fs.sha(args.package / "GERI-AL.bat"),
                        "delegated_action": action, "batch_executed": False},
        "windows_executed": False, "gpu_executed": False, "game_executed": False,
        "fixture_scope": "Valid parser-only EXEs; unmodified real 1.4.0 and 1.4.1 installers and package bytes",
        "model_provider_or_hash_substitution": False}

    def save():
        fs.write_json(args.output / "results.json", result)

    save()
    with tempfile.TemporaryDirectory(prefix="lemmylevni141-cross-version-", dir=args.temp_parent) as temp_name:
        temp = Path(temp_name)
        with zipfile.ZipFile(args.base_zip) as archive:
            expanded = sum(member.file_size for member in archive.infolist())
            fs.require(shutil.disk_usage(args.temp_parent).free >= args.minimum_free_bytes + expanded,
                       "Wait for other filesystem gates: insufficient temporary free space")
            for name in archive.namelist():
                relative = PurePosixPath(name)
                fs.require(not relative.is_absolute() and ".." not in relative.parts, "Unsafe verified ZIP member")
            archive.extractall(temp / "baseline")
        candidates = list((temp / "baseline").glob("*/BUILD-INFO.json"))
        fs.require(len(candidates) == 1, "Ambiguous baseline package directory")
        baseline = candidates[0].parent
        baseline_info = json.loads(candidates[0].read_text())
        fs.require(baseline_info["product_version"] == "1.4.0" and baseline_info["source_revision"] == BASE_REVISION,
                   "Baseline package metadata is not verified final 715a1d4")
        # Compare every extracted file directly with the pinned ZIP member bytes once.
        members = 0
        with zipfile.ZipFile(args.base_zip) as archive:
            for entry in archive.infolist():
                if entry.is_dir():
                    continue
                with archive.open(entry) as stream:
                    expected = hashlib.file_digest(stream, "sha256").hexdigest()
                fs.require(fs.sha(temp / "baseline" / entry.filename) == expected,
                           "Extracted baseline differs from verified ZIP: " + entry.filename)
                members += 1
        result["baseline"].update(extracted_path=str(baseline), extracted_files_verified=members,
                                   critical_manifest_sha256=fs.sha(baseline / "installer/critical-files.txt"),
                                   extracted_byte_identity_verified=True, temporary_extraction_removed_after_run=True)
        save()
        for case_name, bits, imported, proxy in (("x64-dxgi", 64, "d3d12.dll", "dxgi.dll"),
                                                 ("x86-d3d9", 32, "d3d9.dll", "d3d9.dll")):
            case = {"case": case_name, "architecture": bits, "proxy": proxy, "passed": False}
            result["cases"].append(case)
            case_root = temp / case_name
            game = case_root / "oyun [çığ]"
            game.mkdir(parents=True)
            scratch = case_root / "geçici [TEMP]"
            scratch.mkdir()
            env = dict(os.environ, TMPDIR=str(scratch), TMP=str(scratch), TEMP=str(scratch),
                       POWERSHELL_TELEMETRY_OPTOUT="1", DOTNET_CLI_TELEMETRY_OPTOUT="1", POWERSHELL_UPDATECHECK="Off")
            (game / "Game.exe").write_bytes(pe.pe_bytes([imported], 0x14c if bits == 32 else 0x8664))
            (game / "kullanıcı-kaydı.txt").write_bytes("Özel oyun kaydı korunmalı.\n".encode())
            (game / proxy).write_bytes(b"ORIGINAL USER PROXY BEFORE FIRST INSTALL\n")

            def execute(phase, package, operation):
                command = [str(args.pwsh), "-NoProfile", "-NonInteractive", "-File",
                           str(package / "installer/h024/install.ps1"), "-Target", str(game / "Game.exe"),
                           "-Action", operation, "-Mode", "mfg"]
                start = time.monotonic()
                run = subprocess.run(command, env=env, capture_output=True, text=True, timeout=240)
                log = args.output / f"{case_name}-{phase}.log"
                log.write_text(run.stdout + run.stderr, encoding="utf-8")
                result["commands"].append({"case": case_name, "phase": phase, "command": command,
                    "exit_code": run.returncode, "seconds": time.monotonic() - start,
                    "installer_sha256": fs.sha(package / "installer/h024/install.ps1"),
                    "log": str(log), "log_sha256": fs.sha(log)})
                save()
                fs.require(run.returncode == 0, f"{phase} failed: " + run.stdout + run.stderr)

            try:
                fs.require(shutil.disk_usage(args.temp_parent).free >= args.minimum_free_bytes,
                           "Wait for other gates: less than minimum temporary free space")
                execute("install-140", baseline, "install")
                runtime = game / "OptiScaler64" if bits == 32 else game
                host = runtime / "OptiScaler.dll" if bits == 32 else game / proxy
                fs.require(fs.sha(host) == fs.sha(baseline / "opennr/OptiScaler.dll"), "Baseline core bytes differ")
                if bits == 32:
                    fs.require(fs.sha(game / proxy) == fs.sha(baseline / "opennr/x86" / proxy), "Baseline x86 proxy differs")
                settings = {}
                for name in ("OptiScaler.ini", "dlssnr-amd.ini"):
                    path = runtime / name
                    with path.open("ab") as stream:
                        stream.write(b"\n[User141Regression]\nUnknownUserKey=Keep_017_Exact\nUserNumber=0.375\n")
                    settings[name] = fs.sha(path)
                before = fs.inventory(game)
                state_path = game / "lemmylevni-h024-history/state.json"
                state_before = json.loads(state_path.read_text(encoding="utf-8-sig"))
                fs.write_json(args.output / f"{case_name}-before-upgrade.json", before)
                registry = json.loads((runtime / "OptiScaler/components.json").read_text(encoding="utf-8-sig"))
                fs.require(next(c for c in registry["components"] if c["id"] == "core")["version"] == "1.4.0",
                           "Baseline did not install actual 1.4.0 component identity")
                execute("upgrade-141", args.package, "install")
                new_core_sha = fs.sha(args.package / "opennr/OptiScaler.dll")
                fs.require(fs.sha(host) == new_core_sha and new_core_sha != fs.sha(baseline / "opennr/OptiScaler.dll"),
                           "Upgrade did not replace old core with actual 1.4.1 bytes")
                if bits == 32:
                    new_proxy_sha = fs.sha(args.package / "opennr/x86" / proxy)
                    fs.require(fs.sha(game / proxy) == new_proxy_sha and new_proxy_sha != fs.sha(baseline / "opennr/x86" / proxy),
                               "Upgrade did not replace old x86 proxy with actual 1.4.1 bytes")
                    case["new_proxy_sha256"] = new_proxy_sha
                after_settings = {name: fs.sha(runtime / name) for name in settings}
                fs.require(after_settings == settings, "Upgrade changed customized INI bytes/unknown keys")
                registry = json.loads((runtime / "OptiScaler/components.json").read_text(encoding="utf-8-sig"))
                fs.require(next(c for c in registry["components"] if c["id"] == "core")["version"] == "1.4.1",
                           "Upgrade did not install actual 1.4.1 component identity")
                case.update(new_core_sha256=new_core_sha, settings_sha256_before=settings,
                            settings_sha256_after_upgrade=after_settings, settings_bytes_preserved=True)
                fs.write_json(args.output / f"{case_name}-after-upgrade.json", fs.inventory(game))
                execute("geri-al-rollback", args.package, action)
                after = fs.inventory(game)
                fs.write_json(args.output / f"{case_name}-after-rollback.json", after)
                difference = [name for name in sorted(set(before) | set(after)) if before.get(name) != after.get(name)]
                fs.require(not difference, "GERI-AL did not restore full customized baseline: " + repr(difference[:20]))
                fs.require(json.loads(state_path.read_text(encoding="utf-8-sig")) == state_before,
                           "GERI-AL did not restore the previous installation state")
                case.update(passed=True, restored_inventory_entries=len(before),
                            complete_game_snapshot_restored=True, snapshot_excludes_only_history=True,
                            previous_installation_state_restored=True)
            except Exception as error:
                case["error"] = str(error)
            finally:
                shutil.rmtree(case_root)
                save()
            print(case_name + ": " + ("PASS" if case["passed"] else "FAIL " + case["error"]), flush=True)
        fs.require(fs.sha(args.package / "installer/critical-files.txt") == new_manifest_sha, "New package mutated during cases")
        fs.require(fs.sha(baseline / "installer/critical-files.txt") == result["baseline"]["critical_manifest_sha256"],
                   "Baseline package mutated during cases")
    result["passed"] = len(result["cases"]) == 2 and all(case["passed"] for case in result["cases"])
    result["completed_utc"] = datetime.now(timezone.utc).isoformat()
    save()
    print(json.dumps({"passed": result["passed"], "cases": len(result["cases"]), "results": str(args.output / "results.json")}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
