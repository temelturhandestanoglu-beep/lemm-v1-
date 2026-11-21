#!/usr/bin/env python3
"""Run one bounded validation against the recorded, immutable source revision."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def snapshot(repo):
    revision = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"]).decode().strip()
    tree = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD^{tree}"]).decode().strip()
    status = subprocess.check_output(["git", "-C", str(repo), "status", "--porcelain=v1", "--untracked-files=all"]).decode()
    return {"revision": revision, "tree": tree, "status": status}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("cpu", "core"))
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--frozen", type=Path, required=True)
    parser.add_argument("--tools-root", type=Path, required=True)
    args = parser.parse_args()
    repo, out, toolchain = args.repo.resolve(), args.out.resolve(), args.tools_root.resolve()
    frozen = json.loads(args.frozen.read_bytes())
    before = snapshot(repo)
    if before["revision"] != frozen["revision"] or before["tree"] != frozen["tree"] or before["status"]:
        raise SystemExit("Source differs from the clean frozen revision")
    commands = {
        "cpu": [sys.executable, "-B", str(repo / "packaging/v22/run_cpu.py"), "--repo", str(repo), "--out", str(out / "cpu")],
        "core": [sys.executable, "-B", str(repo / "packaging/h025/rebuild/build-optiscaler-cross.py"),
                 "--repo", str(repo), "--out", str(out / "core-build"), "--tools-root", str(toolchain),
                 "--shader-compiler", str(toolchain / "f5-sm5/compile.exe"),
                 "--windows-runner", str(toolchain / "assets/wibo-x86_64"), "--jobs", "6", "--clean"],
    }
    command = commands[args.role]
    out.mkdir(parents=True, exist_ok=True)
    log = out / (args.role + "-console.log")
    receipt = out / ("job-" + args.role + ".json")
    if log.exists() or receipt.exists():
        raise SystemExit("Refusing to overwrite an earlier validation result")
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "ASAN_OPTIONS": "detect_leaks=0", "LSAN_OPTIONS": "detect_leaks=0"}
    env["PATH"] = str(toolchain / "pwsh-7.4.6") + os.pathsep + env.get("PATH", "")
    started = datetime.now(timezone.utc).isoformat()
    clock = time.monotonic()
    print(json.dumps({"role": args.role, "started_at": started, "log": str(log), "revision": frozen["revision"]}), flush=True)
    code = None
    error = None
    try:
        with log.open("xb") as output:
            result = subprocess.run(command, cwd=repo, env=env, stdout=output, stderr=subprocess.STDOUT)
            code = result.returncode
    except Exception as exc:
        error = repr(exc)
    after = snapshot(repo)
    unchanged = before == after
    record = {
        "schema": 1, "role": args.role, "argv": command, "source_revision": frozen["revision"],
        "source_tree": frozen["tree"], "source_before": before, "source_after": after,
        "started_at": started, "completed_at": datetime.now(timezone.utc).isoformat(),
        "seconds": round(time.monotonic() - clock, 3), "exit_code": code, "runner_error": error,
        "passed": code == 0 and error is None and unchanged,
        "log": str(log), "log_sha256": hashlib.sha256(log.read_bytes()).hexdigest() if log.exists() else None,
        "source_clean_before": not before["status"], "source_clean_after": not after["status"], "source_unchanged": unchanged,
        "sanitizer_environment": {key: env.get(key) for key in ("ASAN_OPTIONS", "LSAN_OPTIONS", "UBSAN_OPTIONS")},
        "leak_sanitizer_executed": False, "powershell_path_prefix": str(toolchain / "pwsh-7.4.6"),
        "windows_product_executed": False, "physical_gpu_executed": False, "game_executed": False,
    }
    with receipt.open("x") as stream:
        stream.write(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(record, ensure_ascii=False), flush=True)
    return 0 if record["passed"] else (code if isinstance(code, int) and code > 0 else 1)


if __name__ == "__main__":
    raise SystemExit(main())
