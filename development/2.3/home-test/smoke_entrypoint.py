"""Exercise the real PS5.1 CLI with two Enter inputs, without starting a game."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import time
import zipfile


def inventory(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file() and not p.is_symlink()}


root = Path(sys.argv[1])
evidence = root / "evidence"
game = root / "fixtures/x64-dxgi"
targets = sorted(game.glob("*.exe"))
if len(targets) != 1:
    raise RuntimeError("Expected one previously validated synthetic fixture EXE")
target = targets[0]
output = root / "entrypoint-results"
if output.exists():
    raise RuntimeError("CLI smoke output path already exists")
before = inventory(game)
command = [str(Path(os.environ["WINDIR"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"),
           "-NoProfile", "-ExecutionPolicy", "Bypass", "-STA", "-File", str(root / "Ev-Test.ps1"),
           "-Target", str(target), "-PackageRoot", str(root / "product"), "-OutputRoot", str(output)]
started = time.monotonic()
receipt = dict(schema=1, real_entrypoint=True, synthetic_game_executed=False, dll_executed=False,
               physical_gpu_tested=False, windows_forms_dialog_exercised=False,
               stdin_lines=2, timeout_seconds=60, command=command)
try:
    process = subprocess.run(command, input=b"\r\n\r\n", capture_output=True, timeout=60)
    (evidence / "entrypoint-stdout.log").write_bytes(process.stdout)
    (evidence / "entrypoint-stderr.log").write_bytes(process.stderr)
    receipt["exit_code"] = process.returncode
    receipt["game_files_unchanged"] = inventory(game) == before
    archives = sorted(output.rglob("*.zip")) if output.exists() else []
    receipt["result_zip_count"] = len(archives)
    receipt["partial_files"] = [p.relative_to(output).as_posix() for p in output.rglob("*.partial")]
    if process.returncode != 0 or not receipt["game_files_unchanged"] or len(archives) != 1 or receipt["partial_files"]:
        raise RuntimeError("Real entrypoint did not complete exactly one read-only result ZIP")
    with zipfile.ZipFile(archives[0]) as z:
        if z.testzip() is not None or len(z.namelist()) != len(set(z.namelist())):
            raise RuntimeError("Result ZIP CRC or unique membership failed")
        summaries = [name for name in z.namelist() if name.endswith("ozet.json")]
        if len(summaries) != 1:
            raise RuntimeError("Expected one result summary")
        summary = json.loads(z.read(summaries[0]).decode("utf-8-sig"))
        if summary["game_evidence"] != "oyun_kaniti_yok" or summary["reports_collected"] != 0 or summary["gpu_verified"]:
            raise RuntimeError("No-game entrypoint run incorrectly claimed game evidence")
        receipt["zip_files"] = len(z.namelist())
        receipt["no_game_evidence"] = True
    receipt["result_zip_sha256"] = hashlib.sha256(archives[0].read_bytes()).hexdigest()
    receipt["passed"] = True
except subprocess.TimeoutExpired as exc:
    if exc.stdout:
        (evidence / "entrypoint-stdout.log").write_bytes(exc.stdout)
    if exc.stderr:
        (evidence / "entrypoint-stderr.log").write_bytes(exc.stderr)
    receipt["passed"] = False
    receipt["error"] = "Entry point exceeded 60 second limit"
except Exception as exc:
    receipt["passed"] = False
    receipt["error"] = str(exc)
finally:
    receipt["elapsed_seconds"] = round(time.monotonic() - started, 3)
    (evidence / "entrypoint-smoke.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(receipt, ensure_ascii=False, indent=2))
if not receipt["passed"]:
    raise SystemExit(1)
