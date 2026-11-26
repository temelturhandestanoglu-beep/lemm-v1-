#!/usr/bin/env python3
"""Execute the actual wrapper constructor at allocation/COM/registration faults.

The constructor, creation helper, destructor and QueueIdleSet::Add are extracted
without rewriting their bodies. COM/OS/graphics hooks and inactive QueueIdle are
boundary doubles. The production OwnerRegistry is compiled directly.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess

from test_com_init104 import function

ROOT = Path(__file__).resolve().parents[1]


def run(source, out):
    out.mkdir(parents=True, exist_ok=True)
    manifest = []

    def take(path, signature):
        body = function((source / path).read_text(encoding="utf-8-sig"), signature)
        manifest.append({"path": path, "signature": signature,
                         "sha256": hashlib.sha256(body.encode()).hexdigest()})
        return body

    fixture = (ROOT / "tests/swapchain_constructor104.cpp.in").read_text()
    for marker, path, signature in (
        ("CTOR", "OptiScaler/wrapped/wrapped_swapchain.cpp",
         "WrappedIDXGISwapChain4::WrappedIDXGISwapChain4("),
        ("DTOR", "OptiScaler/wrapped/wrapped_swapchain.cpp",
         "WrappedIDXGISwapChain4::~WrappedIDXGISwapChain4()"),
        ("WRAP", "OptiScaler/wrapped/wrapped_swapchain.h",
         "static WrappedIDXGISwapChain4* WrapCreationReference("),
        ("ADD", "OptiScaler/misc/QueueIdle.h", "    void Add(ID3D12CommandQueue* queue)"),
    ):
        fixture = fixture.replace("@" + marker + "@", take(path, signature))
    unit, binary = out / "actual_constructor.cpp", out / "actual_constructor"
    unit.write_text(fixture)
    command = ["c++", "-std=c++20", "-O1", "-g", "-fsanitize=undefined",
               "-fno-sanitize-recover=all", "-I", str(source), str(unit), "-o", str(binary)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(compiled.stdout + compiled.stderr)
    results = [{"case": "compile", "exit_code": compiled.returncode}]
    if compiled.returncode:
        print(compiled.stderr)
    else:
        for mode in ("queue-owner-alloc", "queue-vector-alloc", "new-owner-late",
                     "existing-owner-late", "hook-late", "d3d11-late", "success-native", "success-proxy"):
            result = subprocess.run([str(binary), mode], capture_output=True, text=True, timeout=20)
            (out / (mode + ".log")).write_text(result.stdout + result.stderr)
            results.append({"case": mode, "exit_code": result.returncode})
            print(("PASS " if result.returncode == 0 else "FAIL ") + mode)
    (out / "results.json").write_text(json.dumps({"production": manifest, "cases": results,
        "scope": "actual constructor/destructor/helper/QueueIdleSet::Add and production OwnerRegistry; boundary doubles",
        "gpu_tested": False, "windows_tested": False}, indent=2) + "\n")
    return int(any(result["exit_code"] for result in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.source.resolve(), args.out.resolve()))
