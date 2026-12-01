#!/usr/bin/env python3
"""Execute production Present admission and pacing sections on CPU.

The complete wrapper entrypoints, LocalPresent's prefix (including its real
resize gate and frame-time bookkeeping), native forwarding statements, FGPresent
admission/marker/lock/tail sections, OwnedMutex and FrameLimit::sleep are copied
verbatim. Graphics preparation, SDK calls and OS sleep are controlled boundaries.
This is not a full LocalPresent/FGPresent, GPU or vendor-host integration test.

Breaks caught: waiting for a held resize gate under DO_NOT_WAIT; preparing or
forwarding a rejected frame; releasing a borrowed mutex; losing Present1 args or
HRESULTs; retaining Reflex/FPS sleep under DO_NOT_WAIT; dropping normal pacing or
the paired PresentEnd marker. A holder release event, not an elapsed-time target,
defines success. The two-second watchdog only makes broken admission terminable.

compose(repo) returns standalone C++ and exact extracted sections for MSVC reuse.
--emit-only exports the same source, case list and SHA manifest without building.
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


PRODUCTION = (
    "OptiScaler/wrapped/wrapped_swapchain.cpp",
    "OptiScaler/hooks/FG_Hooks.cpp",
    "OptiScaler/OwnedMutex.h",
    "OptiScaler/misc/FrameLimit.cpp",
    "OptiScaler/low_latency/ProducerFrameRole.h",
)


def compose(repo):
    wrapped, hook, mutex, limiter, producer_role = [(repo / p).read_text() for p in PRODUCTION]
    local = function(wrapped, "static HRESULT LocalPresent(")
    fg = function(hook, "HRESULT FGHooks::FGPresent(")
    marker_start = fg.index("    const bool dlssgPresent =")
    marker_end = fg.index("    if (willPresent) LegacyLatency::PresentStart();", marker_start)
    # Guide admission has its full-body integration suite. This pacing replay
    # retains the actual native-forwarding lambda after controlled admission.
    forward = function(local, "    const auto forwardNative = ") + ";\n    presentResult=forwardNative();"
    native_start = fg.index("    xefg::GenerationAccess::Lease forwarding(xefgOwner ?")
    native_end = fg.index("\n\n    if (finalImage)", native_start)
    bodies = {
        "observation": (repo / "OptiScaler/framegen/xefg/XeFGPresentObservation.h").read_text().replace("#pragma once", ""),
        "producer_role": producer_role.replace("#pragma once", ""),
        "mutex": mutex[mutex.index("class OwnedMutex"):],
        "wrapper_present": function(wrapped, "HRESULT WrappedIDXGISwapChain4::PresentImpl("),
        "wrapper_present1": function(wrapped, "HRESULT WrappedIDXGISwapChain4::Present1Impl("),
        "local_prefix": local[:local.index("    ID3D11Device* device = nullptr;")],
        "local_forward": "    bool nativeForwarded=false;\n" + forward,
        "fg_prefix": fg[:fg.index("    // Capture may prepare latency")],
        "fg_bookkeeping": function(fg, "    if (willPresent)\n    {\n        // Let's try Dx11"),
        "fg_lock": function(fg, "    if (willPresent && fg != nullptr && fg->IsActive() && !fg->IsPaused() &&\n        config->FGUseMutexForSwapchain"),
        "fg_markers": fg[marker_start:marker_end],
        "fg_forward": fg[native_start:native_end],
        "fg_tail": fg[fg.index("    if (tokenResult == sl::Result::eOk && localToken != nullptr)"):],
        "limiter_target": function(limiter, "float FrameLimit::targetFps()"),
        "limiter_sleep": function(limiter, "void FrameLimit::sleep(bool fgActive)"),
    }
    source = '#define TEST_WRAPPER_OWNER103\n#include "'+str(repo/'tests/host_progress_boundary_stub.h')+'"\n#include "'+str(repo/'tests/fg_lifecycle_boundary103.h')+'"\n'+(repo / "tests/nonblocking_present21_fixture.cpp.in").read_text()
    for name, body in bodies.items():
        source = source.replace("// @" + name + "@", body)
    return source, bodies


LOCAL_CASES = (
    "resize-busy-nonblocking", "resize-free-nonblocking", "resize-busy-blocking",
    "resize-free-blocking", "resize-busy-probe", "resize-free-probe",
    "native-error", "native-busy", "outer-same", "outer-foreign", "outer-probe",
    "no-host", "no-bridge", "shutdown",
)
TAIL_CASES = (
    "nonblocking-token", "nonblocking-no-token", "nonblocking-error",
    "nonblocking-native-busy", "blocking-token", "blocking-no-token",
    "blocking-error", "blocking-native-busy", "probe", "busy-555", "busy-2",
    "same-555", "same-2", "no-optional-mutex", "foreign-blocking",
)
CASES = (
    [["local", name, str(entry), provider] for name in LOCAL_CASES
     for entry in (0, 1) for provider in ("xefg", "dlssg")]
    + [["tail", name, str(entry)] for name in TAIL_CASES for entry in (0, 1)]
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--emit-only", action="store_true")
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    source, bodies = compose(repo)
    cpp, binary = out / "nonblocking_present21.cpp", out / "nonblocking_present21"
    cpp.write_text(source)
    manifest = {
        "scope": __doc__, "cases": CASES,
        "production_sha256": {p: hashlib.sha256((repo / p).read_bytes()).hexdigest() for p in PRODUCTION},
        "extracted_sha256": {k: hashlib.sha256(v.encode()).hexdigest() for k, v in bodies.items()},
        "generated_source_sha256": hashlib.sha256(cpp.read_bytes()).hexdigest(),
        "native_windows_executed": False, "physical_gpu_executed": False, "vendor_host_executed": False,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    if args.emit_only:
        print(cpp)
        return 0
    command = ["g++", "-std=c++20", "-O1", "-g", "-Wall", "-Wextra",
               "-Wno-unused-parameter", "-Wno-unused-variable", "-Wno-missing-field-initializers",
               "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
               "-pthread", str(cpp), "-o", str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(build.stdout + build.stderr)
    rows = []
    if build.returncode:
        print(build.stdout + build.stderr)
    else:
        for argv in CASES:
            try:
                run = subprocess.run([str(binary), *argv], capture_output=True, text=True, timeout=10,
                                     env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0", "LSAN_OPTIONS": "detect_leaks=0"})
                row = {"argv": argv, "exit_code": run.returncode, "output": run.stdout + run.stderr}
            except subprocess.TimeoutExpired as exc:
                row = {"argv": argv, "exit_code": 124, "output": str(exc)}
            rows.append(row)
            (out / ("-".join(argv) + ".log")).write_text(row["output"])
            print(" ".join(argv), row["exit_code"], row["output"].strip(), flush=True)
    (out / "results.json").write_text(json.dumps({"command": command, "compile_exit_code": build.returncode,
                                                 "cases": rows, **{k: v for k, v in manifest.items() if k != "cases"}}, indent=2) + "\n")
    return int(bool(build.returncode) or len(rows) != len(CASES) or any(r["exit_code"] for r in rows))


if __name__ == "__main__":
    raise SystemExit(main())
