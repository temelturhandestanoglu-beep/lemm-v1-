#!/usr/bin/env python3
"""Replay the complete LocalPresent and production DLSSG frame-type notification.

Breaks caught: consuming a DLSSG type/counter before a locally rejected Present;
notifying before deferred title work or the Daniel safety observation; losing the
Present/Present1 arguments, HRESULT or a notification on a forwarded error.

The full LocalPresent function, dlssg_types_presents, dlssg_present, and
AntiLag2::set_async_marker are extracted unchanged. Windows COM/SDK, optional
render work, and the driver call are CPU boundary spies. The real resize gate is
a std::shared_mutex. This is not a Windows/GPU/driver timing or frame-type oracle;
the separate multiplier/modulo classification defect is deliberately not fixed
or accepted by this test.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


PRODUCTION = (
    "OptiScaler/wrapped/wrapped_swapchain.cpp",
    "OptiScaler/low_latency/input/input_common.cpp",
    "OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp",
)


def function(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


def compose(repo):
    wrapped, common, antilag = [(repo / path).read_text() for path in PRODUCTION]
    extracted = {
        "local_present": function(wrapped, "static HRESULT LocalPresent("),
        "types_presents": function(common, "bool InputCommon::dlssg_types_presents()"),
        "dlssg_present": function(common, "void InputCommon::dlssg_present()"),
        "antilag_marker": function(antilag, "void AntiLag2::set_async_marker("),
    }
    fixture = (repo / "tests/dlssg_present_marker_boundary.cpp.in").read_text()
    for name, source in extracted.items():
        fixture = fixture.replace("// @" + name + "@", source)
    return fixture, extracted


CASES = (
    "deferred", "repeated-deferred", "accepted", "native-busy", "native-error",
    "probe", "resize-rejected", "nonblocking", "foreign-chain", "force-vsync-off",
    "force-vsync-on", "shutdown", "xefg", "fsrfg",
    "xefg-to-dlssg", "fsrfg-to-dlssg", "dlssg-to-fsrfg",
    "deferred-exception", "blocked-timeline",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--emit-only", action="store_true")
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    source, extracted = compose(repo)
    cpp, binary = out / "dlssg_present_marker_boundary.cpp", out / "dlssg_present_marker_boundary"
    cpp.write_text(source)
    cases = [[case, str(entry)] for case in CASES for entry in (0, 1)]
    manifest = {
        "scope": __doc__,
        "cases": cases,
        "production_sha256": {path: hashlib.sha256((repo / path).read_bytes()).hexdigest() for path in PRODUCTION},
        "extracted_sha256": {name: hashlib.sha256(body.encode()).hexdigest() for name, body in extracted.items()},
        "generated_source_sha256": hashlib.sha256(cpp.read_bytes()).hexdigest(),
        "native_windows_executed": False,
        "physical_gpu_executed": False,
        "vendor_host_executed": False,
        "modulo_frame_type_defect_resolved": False,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    if args.emit_only:
        print(cpp)
        return 0
    command = ["c++", "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Wno-unused-parameter",
               "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer",
               "-fno-pie", "-no-pie", "-pthread", "-I" + str(repo / "OptiScaler"), str(cpp), "-o", str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(build.stdout + build.stderr)
    rows = []
    if build.returncode:
        print(build.stdout + build.stderr)
    else:
        for argv in cases:
            try:
                run = subprocess.run([str(binary), *argv], capture_output=True, text=True, timeout=10,
                                     env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0", "LSAN_OPTIONS": "detect_leaks=0"})
                row = {"argv": argv, "exit_code": run.returncode, "output": run.stdout + run.stderr}
            except subprocess.TimeoutExpired as error:
                row = {"argv": argv, "exit_code": 124, "output": str(error)}
            rows.append(row)
            (out / ("-".join(argv) + ".log")).write_text(row["output"])
            print(" ".join(argv), row["exit_code"], row["output"].strip(), flush=True)
    report = {**manifest, "compile_command": command, "compile_exit_code": build.returncode, "cases": rows}
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(bool(build.returncode) or len(rows) != len(cases) or any(row["exit_code"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
