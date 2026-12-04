#!/usr/bin/env python3
"""Run current depth performance/lifecycle contracts with actual production bodies.

The v24 native fixture remains available only for historical source replay.
This suite uses the snapshot/lease contract; see depth_perf25_contracts.md for
the explicit retained/replaced/retired oracle mapping. No native GPU claim.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

TESTS = Path(__file__).resolve().parent
PATHS = (
    "OptiScaler/dlssnr/amd/DepthProvenance.h",
    "OptiScaler/dlssnr/amd/DepthSubmission.h",
    "OptiScaler/dlssnr/amd/DepthGuideLease.h",
    "OptiScaler/dlssnr/amd/Dx12SceneDepth.h",
    "OptiScaler/menu/menu_overlay_dx.cpp",
    "OptiScaler/dlssnr/submission/SubmissionTls.h",
)
CASES = (
    "continuous", "off-on", "null-queue", "new-queue", "new-size", "signal-recovery", "still-disabled",
    "stale-list", "dirty-frame-rearm", "paused-barrier", "late-sample", "drop-sample",
    "capture-sidecar-format", "capture-sidecar-same-format", "threshold", "ambiguous",
    "warm-standard", "warm-reversed", "busy-slots-nonblocking", "after-discovery",
    "descriptor-rearm", "unrelated-fence-no-reuse",
    "caller-off", "caller-null", "caller-target", "caller-feature", "caller-runtime", "caller-no-provider",
    "caller-foreign", "caller-interop", "caller-no-owner", "caller-alias",
    # 1.1.8: caller-dlssg/anr/daniel retired; they checked the provider label of the DX12 ordered-guide log,
    # which went with Lemmylevni's FG hooks (tests/RETIRED-1.1.8.md)
    "unsubmitted-list", "unforwarded-guide-discard", "held-guide-no-overwrite", "idle-cleanup",
)
MUTATIONS = {
    "overwrite-busy": (
        "if(slot && (slot->possiblySubmitted || slot->out.use_count()!=1)) continue;",
        "if(slot && slot->out.use_count()!=1) continue;"),
    "overwrite-guide": (
        "if(slot && (slot->possiblySubmitted || slot->out.use_count()!=1)) continue;",
        "if(slot && slot->possiblySubmitted) continue;"),
    "warm-sampling": ("const bool sample = reversed < 0;", "const bool sample = true;"),
    "phantom-fresh": (
        "const bool fresh=snapshot && selection && Convert(q,snapshot,wantReversed);",
        "const bool fresh=!snapshot || (selection && Convert(q,snapshot,wantReversed));"),
    "accept-old-sample": (
        "if(!selection || reversed>=0 || slot->sampleGeneration!=selection->generation) continue;",
        "if(reversed>=0) continue;"),
}


def native_unit(repo):
    from test_depth_perf24 import without_includes, between, exact_shader, substitute_once
    sys.path.insert(0, str(TESTS / "native_pending_gpu21"))
    from prepare import extract

    sources = {path: (repo / path).read_bytes() for path in PATHS}
    spans = []

    def body(path, marker, semicolon=False):
        start, end = extract(sources[path], marker.encode())
        raw = sources[path][start:end]
        spans.append({"source": path, "marker": marker, "start": start, "end_exclusive": end,
                      "sha256": hashlib.sha256(raw).hexdigest()})
        return raw.decode() + (";" if semicolon else "")

    submission = PATHS[1]
    definitions = (
        ("struct Plane\n", True), ("inline D3D12_RESOURCE_DESC BufferDesc(", False),
        ('struct __declspec(uuid("3356bbde-d7a1-41cc-be4d-4015c18aa85e")) Capture', True),
        ('struct __declspec(uuid("140b80b8-f103-4f4b-b1a1-90771366bef0")) NativeRecord', True),
        ("struct Proof\n", True), ("struct Snapshot\n", True), ("struct Selection\n", True),
        ("class SubmissionBook\n", True), ("class TemporalPhysicalScope104", True), ("inline void PhysicalExecute(", False),
    )
    tracker_source = sources[PATHS[3]].decode()
    # Only test visibility changes. Setup, allocation, dispatch, collection and
    # tracking decisions are all retained; the D3D methods are external doubles.
    tracker = without_includes(tracker_source).replace("class Tracker", "struct Tracker").replace("  private:", "  public:")
    shader = exact_shader(tracker_source)
    shader = re.sub(r":register\([tub]\d+\)", "", shader)
    shader = re.sub(r"cbuffer \w+\{(.*?)\};", r"\1", shader)
    shader = shader.replace("[numthreads(8,8,1)]", "").replace(":SV_DispatchThreadID", "")
    operation = re.search(r"uint width,height,pitch,mode,invert,(\w+);", shader)[1]

    menu = sources[PATHS[4]].decode()
    fn = menu[menu.index("void MenuOverlayDx::FinalImageFrameGen("):]
    # 1.1.8 (OpenNR's FinalImageFrameGen with Lemmylevni's scene depth kept): the eligibility and the source
    # qualification come first, then the depth tracking before NR's Render, then the disabled path.
    qualification = between(fn, "    if (state.swapchainInteropApi", "    // The game's queue: XeFG runs")
    eligibility = between(fn, "    if (!AmdPresentExperimental::IsTarget() ||", "        auto settings =")
    tracking = between(fn, "        const bool depthRequested", "        ready = AmdPresentExperimental::Render(")
    disabled = between(fn[fn.index("        ready = AmdPresentExperimental::Render("):], "    else\n    {", "    if (!xefg)")
    caller = (qualification + eligibility + tracking + "        output = sceneDepth.Source(queue);\n    }\n" + disabled)
    legacy = (TESTS / "depth_perf24_native.cpp.in").read_text()
    caller_fixture = between(legacy, "// Execute the real native source guard", "bool callerTest(")
    caller_fixture = substitute_once(caller_fixture, "// @NATIVE_CALLER@", caller)
    caller_fixture += "\n"
    inserts = {
        "SUBMISSION_IDENTITY": "namespace DlssNr::Submission {\n" + next(line for line in sources[PATHS[5]].decode().splitlines() if line.startswith('inline ') and 'g_submissionMutex104;' in line) + "\n" + body(PATHS[5], "class PhysicalSubmissionScope104", True) + "\n}",
        "SHADER": shader,
        "SHADER_OPERATION": "Shader::" + operation,
        "PROVENANCE": without_includes(sources[PATHS[0]].decode()),
        "SUBMISSION": "\n".join(body(submission, marker, semicolon) for marker, semicolon in definitions),
        "NEW_RECORDING": body(submission, "inline void NewRecording("),
        "GUIDE": without_includes(sources[PATHS[2]].decode()),
        "TRACKER": tracker,
        "CALLER_FIXTURE": "namespace DlssNr::AmdBridge { bool EnsureSubmissionHook(ID3D12CommandQueue*,bool){return false;} }\n" + caller_fixture,
        "CASES": (TESTS / "depth_perf25_cases.cpp.in").read_text(),
    }
    unit = (TESTS / "depth_perf25_native.cpp.in").read_text()
    for key, value in inserts.items():
        unit = substitute_once(unit, "// @" + key + "@", value)
    manifest = {
        "contract": "physical snapshot and guide lease",
        "sources_sha256": {path: hashlib.sha256(raw).hexdigest() for path, raw in sources.items()},
        "spans": spans, "native_gpu_execution": False,
        "real": ["Plane", "Capture", "NativeRecord", "Proof", "Snapshot", "SubmissionBook", "PhysicalExecute", "PhysicalSubmissionScope104",
                 "Output", "GuideLease", "Conversion", "Tracker", "native caller guards", "shader arithmetic"],
        "controlled": ["D3D API and COM storage", "native implementation qualification",
                       "command execution/fence completion", "untagged temporal adapter passthrough", "one shader sample per dispatch"],
        "legacy_mapping": "tests/depth_perf25_contracts.md",
    }
    return unit, manifest


def run(repo, out, mutation=None, selected_cases=None):
    out.mkdir(parents=True, exist_ok=True)
    unit, manifest = native_unit(repo)
    cases = selected_cases or CASES
    if mutation:
        before, after = MUTATIONS[mutation]
        if unit.count(before) != 1:
            raise ValueError(f"missing or ambiguous mutation anchor: {mutation}")
        unit = unit.replace(before, after)
        manifest["generated_only_mutation"] = {"name": mutation, "before": before, "after": after}
    (out / "native.cpp").write_text(unit)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    binary = out / "native"
    command = [os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
               "-Wno-unused-parameter", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
               "-fno-omit-frame-pointer", "-no-pie", str(out / "native.cpp"), "-o", str(binary)]
    built = subprocess.run(command, capture_output=True, text=True)
    (out / "build.log").write_text(built.stdout + built.stderr)
    results = []
    if built.returncode:
        print(built.stdout + built.stderr, end="")
    else:
        for case in cases:
            completed = subprocess.run([str(binary.resolve()), case], capture_output=True, text=True, timeout=15,
                                       env=dict(os.environ, ASAN_OPTIONS="detect_leaks=0", LSAN_OPTIONS="detect_leaks=0"))
            (out / (case + ".log")).write_text(completed.stdout + completed.stderr)
            results.append({"case": case, "exit": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr})
            print(case, completed.returncode, completed.stdout.strip(), completed.stderr.strip())
    report = {"manifest": manifest, "build_command": command, "build_exit": built.returncode, "cases": results,
              "passed": built.returncode == 0 and len(results) == len(cases) and all(r["exit"] == 0 for r in results)}
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not report["passed"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=TESTS.parent)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mutation", choices=MUTATIONS)
    parser.add_argument("--case", choices=CASES, action="append", dest="selected_cases")
    args = parser.parse_args()
    raise SystemExit(run(args.repo.resolve(), args.out.resolve(), args.mutation, args.selected_cases))
