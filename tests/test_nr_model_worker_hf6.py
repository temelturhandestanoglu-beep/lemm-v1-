#!/usr/bin/env python3
"""Exercise the actual host descriptor/key invariant. Exit 1 on mismatch, 2 on fixture failure."""
import argparse
from nr_model_layout_fixture import native_layout
from nr_control_fixture import controls as include_controls
from nr_asset_config_fixture import methods as config_methods
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile


BACKEND = "OptiScaler/dlssnr/backend/LmxxfBackend.cpp"
HOST = "OptiScaler/dlssnr/backend/LmxxfBackend.h"
CONFIG = "OptiScaler/Config.h"
FIXTURE = "tests/nr_prepare2381.cpp.in"
CASES = ("unchanged", "original-changed", "passes-changed", "unlock-changed", "controls-failed", "cached-controls","controls-unwind","controls-no-session","controls-no-function","controls-normal-reject","controls-log-window","equivalent-unlock",
         "encoding", "nits", "scale", "follow", "drs-auto", "drs-always", "temporal", "cosmetic", "follow-no-motion", "clamped-scale")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path, help="output directory for text logs and hashes")
    args = parser.parse_args()
    repo, out = args.source.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    temporary=tempfile.TemporaryDirectory(prefix="hf6-model-worker-")
    build=Path(temporary.name)
    driver = Path(__file__).resolve().with_name("nr_model_worker_hf6.cpp.in")
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "--source", str(repo), "--out", str(out)]
    (out / "command.txt").write_text(shlex.join(command) + "\n")
    evidence = {
        "git_repo": str(repo), "source_read": "working tree",
        "files_sha256": {}, "excerpts": [], "fixture_files_sha256": {
            driver.name: digest(driver.read_bytes()),
            Path(__file__).name: digest(Path(__file__).read_bytes()),
        }, "temporary_build": str(build), "runs": [],
    }
    sources = {}

    def read(path):
        if path not in sources:
            data = (repo / path).read_bytes()
            evidence["files_sha256"][path] = digest(data)
            sources[path] = data.decode("utf-8")
        return sources[path]

    def excerpt(path, first, end, *, include_end=False):
        body = read(path)
        start = body.index(first)
        stop = body.index(end, start + len(first)) + (len(end) if include_end else 0)
        part = body[start:stop]
        evidence["excerpts"].append({
            "file": path, "first_line": 1 + body.count("\n", 0, start),
            "last_line": 1 + body.count("\n", 0, stop - 1), "starts_with": first,
            "sha256": digest(part.encode()),
        })
        return part

    def function(signature):
        # The closing brace of each selected fixed-revision function is at column zero.
        return excerpt(BACKEND, signature, "\n}", include_end=True)

    # Existing test seams supply the OS queue, D3D stubs, hot session and recording ABI callback.
    # The fixture's dummy MochizukiFrame, its fake option type and its old test main are excluded.
    prefix = excerpt(FIXTURE, '#include "diagnostics/FaultEvidenceOperations.h"', "struct ColorEncoding{") + "}\n"
    custom_optional = excerpt(CONFIG, "enum HasDefaultValue", "constexpr inline int UnboundKey")
    fields = []
    for name in ("LmxxfTemporal", "MochizukiTemporal", "MochizukiOriginalModel",
                 "MochizukiInt4", "MochizukiCascadeDetail", "MochizukiAntiHalo", "MochizukiPassEstimate"):
        field = next(line for line in read(CONFIG).splitlines() if "CustomOptional<" in line and f" {name} {{" in line)
        fields.append(excerpt(CONFIG, field, "\n"))
    reno = excerpt(CONFIG, "#define MZR_F", "#undef MZR_B", include_end=True)
    config = "\n".join(['#include "dlssnr/backend/NrAssetValidity.h"', "struct Config {", "// @CONTROL_CONFIG@", *fields, reno, config_methods(),
                        "static Config* Instance() { static Config value; return &value; }", "};"])
    controls = excerpt(FIXTURE, "namespace LemmylevniControls{", "struct MochizukiFrameSettings{")
    host_seams = excerpt(FIXTURE, "// @CONTROL_CONSUMER@", "    void RecordGuideInfo(")
    model_fields = excerpt(HOST, "    struct PreparationView {", "    friend struct IdleRegistration;")
    assert host_seams.count("// @MODEL_TYPES@") == 1
    host_seams = host_seams.replace("// @MODEL_TYPES@", model_fields) + "};\n"
    model_settings = excerpt(BACKEND, "struct MochizukiFrameSettings", "// steps (the bridge's Settings::modelScale)")
    model = function("MochizukiFrameSettings MochizukiFrame(const Config& cfg)")
    session = excerpt(BACKEND, "namespace { struct SessionPreparation", "void LmxxfBackend::SetLiveDemand")
    task = excerpt(BACKEND, "struct LmxxfBackend::ModelPreparation {", "DWORD WINAPI LmxxfBackend::PrepareModelWorker(")
    methods = [function(signature) for signature in (
        "DWORD WINAPI LmxxfBackend::PrepareModelWorker(",
        "Live::Preparation LmxxfBackend::PrepareAsync(",
        "Live::Preparation LmxxfBackend::Prepare(",
    )]
    unit = build / "model-worker.cpp"
    unit.write_text(include_controls(repo,"\n".join([prefix, custom_optional, config, controls, host_seams,
                               model_settings, model, session, task, "// @CONTROL_HOST@", *methods, "}", native_layout(read), driver.read_text()]),config_has_reno=True))
    evidence["translation_unit_sha256"] = digest(unit.read_bytes())
    binary = build / "model-worker"
    cxx = shutil.which("c++")
    if not cxx:
        raise RuntimeError("c++ not found")
    evidence["compiler"] = subprocess.check_output([cxx, "--version"], text=True).splitlines()[0]
    compile_cmd = [cxx, "-std=c++20", "-O1", "-g", "-pthread", "-Wall", "-Wextra", "-Werror",
                   "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
                   "-I", str(repo / "tests"), "-I", str(repo / "OptiScaler"), "-I", str((repo/BACKEND).parent), "-I", str((repo/BACKEND).parent/"mochizuki_runtime"), str(unit), "-o", str(binary)]
    compiled = subprocess.run(compile_cmd, capture_output=True, text=True)
    evidence["compile"] = {"argv": compile_cmd, "exit": compiled.returncode}
    (out / "compile.log").write_text("$ " + shlex.join(compile_cmd) + "\n" + compiled.stdout + compiled.stderr +
                                     f"exit={compiled.returncode}\n")
    # LeakSanitizer requires ptrace, unavailable here. Match the existing 2381
    # fixture's ASan setting and leave address and undefined-behaviour checks on.
    sanitizer_env = {"ASAN_OPTIONS": "detect_leaks=0", "UBSAN_OPTIONS": "halt_on_error=1"}
    status = 2 if compiled.returncode else 0
    if not status:
        for case in CASES:
            argv = [str(binary), case]
            env = {**os.environ, **sanitizer_env}
            try:
                run = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=15)
                code, output = run.returncode, run.stdout + run.stderr
            except subprocess.TimeoutExpired:
                code, output = 124, "HARNESS ERROR: timeout waiting for worker barrier or completion\n"
            (out / (case + ".log")).write_text("$ " + shlex.join(argv) + "\n" + output + f"exit={code}\n")
            failed_invariant = code == 1 and f"invariant=FAIL case={case}\n" in output
            passed_invariant = code == 0 and f"invariant=PASS case={case}\n" in output
            status = max(status, 0 if passed_invariant else 1 if failed_invariant else 2)
            print(f"{case} exit={code}\n{output}", end="")
            evidence["runs"].append({"case": case, "argv": argv, "exit": code,
                                     "log": case + ".log", "invariant_failed": failed_invariant})
    else:
        print(compiled.stderr, file=sys.stderr)
    evidence["process_environment"] = sanitizer_env
    evidence["passed"] = status == 0
    evidence["exit"] = status
    (out / "results.json").write_text(json.dumps(evidence, indent=2) + "\n")
    temporary.cleanup()
    return status


if __name__ == "__main__":
    raise SystemExit(main())
