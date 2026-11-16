#!/usr/bin/env python3
"""Run the complete composition hook against counted COM/native boundaries.

The regression is the pinned pre3 host's invalid composition probe reaching
native DXGI instead of returning an empty result for its existing HWND fallback.
The known caller and exact descriptor must be rejected before queue queries;
the returned NodeMask scenarios are boundary cases, not Windows measurements.
This executes production code on CPU; it does not run Windows or the host DLL.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def function(source, signature):
    start = source.index(signature)
    end = source.index("{", start) + 1
    depth = 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    hook = function(
        (root / "OptiScaler/hooks/DxgiFactory_Hooks.cpp").read_text(),
        "HRESULT DxgiFactoryHooks::CreateSwapChainForComposition(",
    )
    caller = function(
        (root / "OptiScaler/framegen/nvngx/DanielRuntime.cpp").read_text(),
        "bool IsHostCaller(",
    )
    fixture = Path(__file__).with_name("daniel_composition_probe.cpp.in").read_text()
    unit = out / "daniel_composition_probe.cpp"
    unit.write_text(fixture.replace("// @HOST_CALLER@", caller).replace("// @COMPOSITION_HOOK@", hook))
    binary = out / "daniel_composition_probe"
    command = [
        "c++", "-std=c++20", "-g", "-O1", "-fsanitize=address,undefined",
        "-fno-sanitize-recover=all", "-fno-pie", "-no-pie", str(unit), "-o", str(binary),
    ]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(compiled.stdout + compiled.stderr)
    cases = [
        "probe", "host-image-first-byte", "host-image-last-byte", "foreign-caller",
        "host-image-end", "host-image-before", "unpublished-host", "null-caller",
        "null-factory", "null-device", "null-desc", "null-output", "restrict-output",
        "width", "height", "format", "stereo", "sample-count", "sample-quality",
        "usage", "buffers", "scaling", "swap-effect", "alpha", "flags",
        "normal-composition", "not-command-queue", "empty-queue-interface",
        "query-failure", "reported-node-one",
        "compute-queue", "copy-queue", "queue-priority", "queue-flags", "queue-node",
    ]
    rows = []
    if compiled.returncode:
        print(compiled.stderr)
    else:
        for case in cases:
            run = subprocess.run(
                [str(binary), case], capture_output=True, text=True, timeout=15,
                env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0", "UBSAN_OPTIONS": "halt_on_error=1"},
            )
            rows.append({"case": case, "exit_code": run.returncode, "output": run.stdout + run.stderr})
            print(case, run.returncode, (run.stdout + run.stderr).strip())
    (out / "results.json").write_text(json.dumps({
        "compile_exit_code": compiled.returncode,
        "cases": rows,
        "production_sha256": hashlib.sha256((hook + "\n" + caller).encode()).hexdigest(),
        "composition_hook_sha256": hashlib.sha256(hook.encode()).hexdigest(),
        "host_caller_sha256": hashlib.sha256(caller.encode()).hexdigest(),
        "windows_executed": False,
        "gpu_executed": False,
        "native_host_fallback_executed": False,
        "boundary": "Complete production composition hook and caller classifier; counted COM/native DXGI substitutes",
    }, indent=2) + "\n")
    return int(compiled.returncode != 0 or any(row["exit_code"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
