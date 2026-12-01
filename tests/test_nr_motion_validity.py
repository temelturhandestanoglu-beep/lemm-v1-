#!/usr/bin/env python3
"""Exercise released NR frame construction, routing and temporal admission on CPU.

The production Frame declaration, final-image initialization, foveation routing,
and backend temporal predicate are extracted verbatim. FlowContinuity,
SourceHistory and foveation admission/scope helpers are included from production.
The excluded producer boundary supplies an already accepted frame identity and
no scene-cut input. D3D12 resource objects and the GPU warp operation are doubled.
This is not a Windows, GPU, image-quality, model-pass or FPS test.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


CASES = (
    "invalid-normal",
    "invalid-foveated",
    "invalid-warp-refused",
    "invalid-unsupported-transport",
    "invalid-unsupported-drs",
    "consecutive-invalid-normal",
    "consecutive-invalid-warp-refused",
    "valid-fg-ineligible-normal",
    "valid-fg-ineligible-foveated",
    "valid-fg-ineligible-warp-refused",
    "valid-fg-ineligible-unsupported",
    "captured-depth-preserved",
    "synthetic-depth-not-forwarded",
    "source-reset-preserved",
    "flow-recovered-reset",
    "temporal-switch-off-preserves-motion",
)

PRODUCTION = (
    "OptiScaler/dlssnr/amd/PresentExperimental.h",
    "OptiScaler/dlssnr/backend/LmxxfBackend.cpp",
    "OptiScaler/dlssnr/amd/AmdPreSr.h",
    "OptiScaler/dlssnr/amd/FlowContinuity.h",
    "OptiScaler/dlssnr/amd/NrFlowContinuity.h",
    "OptiScaler/dlssnr/backend/LegacyFrameHistory.h",
    "OptiScaler/dlssnr/amd/FoveationStatus.h",
    "OptiScaler/dlssnr/amd/FoveationMath.h",
    "OptiScaler/dlssnr/amd/FoveationLifetime.h",
    "OptiScaler/framegen/lifecycle/FrameBundle.h",
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def braced_block(text, marker):
    start = text.index(marker)
    end = text.index("{", start) + 1
    depth = 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def extract(present, backend, declarations):
    frame_start = present.index("    bool Frame(ID3D12Resource* back,")
    init_start = present.index("        AmdPreSr::Frame f {};", frame_start)
    init_end = present.index("        settings.passes =", init_start)
    routing_start = present.index("        namespace Fov = AmdPreSr::Foveation;", init_end)
    routing_end = present.index("        const bool foveated =", routing_start)
    predicate_start = backend.index("    const bool temporal =")
    predicate_end = backend.index(";", predicate_start) + 1
    return {
        "FRAME_DECLARATION": braced_block(declarations, "struct Frame\n") + ";",
        "FRAME_INITIALIZATION": present[init_start:init_end],
        "FOVEATION_ROUTING": present[routing_start:routing_end],
        "TEMPORAL_PREDICATE": backend[predicate_start:predicate_end],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    before = {name: (root / name).read_bytes() for name in PRODUCTION}
    sections = extract(*(before[name].decode() for name in PRODUCTION[:3]))
    fixture_path = Path(__file__).with_name("nr_motion_validity.cpp.in")
    unit = fixture_path.read_text()
    for name, body in sections.items():
        unit = unit.replace("// @PRODUCTION_" + name + "@", body)
        (output / (name.lower() + ".cpp.txt")).write_text(body + "\n")
    source = output / "nr-motion-validity.cpp"
    binary = output / "nr-motion-validity"
    source.write_text(unit)
    command = [
        "g++", "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
        "-fsanitize=undefined", "-fno-sanitize-recover=all",
        "-I" + str(root / "OptiScaler"), str(source), "-o", str(binary),
    ]
    build = subprocess.run(command, capture_output=True, text=True, timeout=60)
    (output / "compile.log").write_text(build.stdout + build.stderr)
    records = []
    if build.returncode == 0:
        for case in CASES:
            run = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=10)
            result = {"case": case, "exit_code": run.returncode, "output": run.stdout + run.stderr}
            records.append(result)
            (output / (case + ".log")).write_text(result["output"])
            print(result["output"].strip(), flush=True)
    else:
        print(build.stdout + build.stderr, end="")
    unchanged = {name: (root / name).read_bytes() == content for name, content in before.items()}
    passed = build.returncode == 0 and len(records) == len(CASES) and all(r["exit_code"] == 0 for r in records)
    report = {
        "passed": passed and all(unchanged.values()),
        "invocation": [sys.executable, "-B", str(Path(__file__).resolve()), "--out", str(output)],
        "compile_command": command,
        "compile_exit_code": build.returncode,
        "cases": records,
        "production_sha256": {name: sha256(content) for name, content in before.items()},
        "production_unchanged": unchanged,
        "extracted_sha256": {name: sha256(body.encode()) for name, body in sections.items()},
        "fixture_sha256": sha256(fixture_path.read_bytes()),
        "runner_sha256": sha256(Path(__file__).read_bytes()),
        "windows_executed": False,
        "gpu_executed": False,
        "provider_executed": False,
        "scope": __doc__,
    }
    (output / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    failed = sum(r["exit_code"] != 0 for r in records)
    print(f"compile_exit={build.returncode} cases={len(records)} failed={failed} production_unchanged={all(unchanged.values())}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
