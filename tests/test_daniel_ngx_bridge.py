#!/usr/bin/env python3
"""Exercise the production Daniel public-core NGX bridge on a CPU.

The fixture includes the production header and the bundled NVIDIA public
headers directly. Only the injected NGX functions and opaque graphics objects
are fakes. This does not load NeuralHub, run Windows, execute GPU commands, or
prove the Daniel-specific GetCurrentSettings callback ABI.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess


CASES = [
    "evaluate-timing",
    "capability-ownership-fg-only",
    "foreign-parameter-forwarding",
    "failed-init-blocks-dependents",
    "missing-exports",
    "capability-query-failure",
    "capability-error-object-cleanup",
    "capability-null-success",
    "unknown-capacity",
    "cleanup-failure",
    "feature-scope",
    "null-arguments",
    "create-null-success",
    "create-error-handle",
    "callback-absence",
    "callback-trampoline-required",
    "release-failure",
    "shutdown-failure",
    "shutdown-success",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", action="append", choices=CASES)
    parser.add_argument("--compiler", default=os.environ.get("CXX", "c++"))
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = out / "daniel_ngx_bridge.cpp"
    source.write_bytes((root / "tests/daniel_ngx_bridge.cpp.in").read_bytes())
    binary = out / "daniel_ngx_bridge"
    header = root / "OptiScaler/framegen/nvngx/DanielNgxBridge.h"
    command = [args.compiler, "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
               "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer",
               "-fno-pie", "-no-pie", "-I" + str(root / "OptiScaler"),
               "-I" + str(root / "external/nvngx_dlss_sdk"), str(source), "-o", str(binary)]
    compile_result = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(compile_result.stdout + compile_result.stderr)
    records = []
    commands = [command]
    if compile_result.returncode == 0:
        for case in args.case or CASES:
            run = [str(binary), case]
            commands.append(run)
            # LeakSanitizer is unsupported under this runner's ptrace boundary.
            # The fake host tracks allocations/deallocation independently; ASan
            # and UBSan still instrument the real bridge and the whole fixture.
            result = subprocess.run(run, capture_output=True, text=True,
                                    env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
            (out / (case + ".log")).write_text(result.stdout + result.stderr)
            records.append({"case": case, "exit_code": result.returncode,
                            "stdout": result.stdout, "stderr": result.stderr})
            print(case, "exit=" + str(result.returncode), result.stdout.strip(), result.stderr.strip(), flush=True)
    else:
        print(compile_result.stderr, end="")
    (out / "commands.json").write_text(json.dumps(commands, indent=2) + "\n")
    (out / "commands.txt").write_text("\n".join(shlex.join(command) for command in commands) + "\n")
    report = {
        "compile_command": command,
        "compile_exit_code": compile_result.returncode,
        "production_sha256": hashlib.sha256(header.read_bytes()).hexdigest() if header.exists() else None,
        "fixture_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "cases": records,
        "boundaries": "Injected NGX functions and opaque graphics objects are fake; the production bridge and NVIDIA public headers are real.",
        "sanitizers": ["AddressSanitizer", "UndefinedBehaviorSanitizer"],
        "leak_sanitizer": "disabled: ptrace runner; explicit fake-host ownership assertions used",
        "windows_executed": False,
        "real_host_executed": False,
        "gpu_executed": False,
        "daniel_callback_abi_verified": False,
    }
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(compile_result.returncode != 0 or any(record["exit_code"] != 0 for record in records))


if __name__ == "__main__":
    raise SystemExit(main())
