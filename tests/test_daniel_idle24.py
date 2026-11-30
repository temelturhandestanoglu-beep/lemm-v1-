#!/usr/bin/env python3
"""Replay the Daniel idle shutdown path with real lifecycle bodies and controlled SDK boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from test_daniel_pending_retirement import compose, function


CASES = [
    "daniel-disabled-steady", "daniel-first-disable-duplicates", "non-daniel-disabled-steady",
    "daniel-enabled-stable-count", "daniel-disabled-rejected-retry", "daniel-disabled-busy-retry",
    "explicit-full-off-remains-uncached", "retained-off-needs-full-off", "observed-external-on-needs-off",
    "inactive-sdk-on", "reflex-failure", "reflex-missing", "game-reflex", "stronger-reentrant",
    "mutation-during-reflex", "settled-busy", "change-viewport", "change-dlssg-setter",
    "change-reflex-setter", "change-device", "change-swapchain", "change-global-chain", "change-bound-owner",
    "change-generation", "change-queue", "change-settings", "change-swapchain-settings", "change-enabled-period",
    "change-output-period", "change-replacement-period", "second-presenter", "shutdown-transaction-admission", "missing-dlssg-admission",
]


ROUTES = {
    "bridge": ("OptiScaler/with_dx12/dx11_with_dx12_sc.cpp",
               "_fg->SetFrameTimeDelta(std::clamp", "if (usable || !_fg->FrameGenerationContext()",
               "const bool readerMatches=", 12),
    "native": ("OptiScaler/menu/menu_overlay_dx.cpp",
               "fg->SetFrameTimeDelta(_nativeFrameReturn.IntervalFor", "if (usable || fg->FrameGenerationContext()",
               "// Frame generation on", 4),
    "dx9": ("OptiScaler/with_dx12/dx9_with_dx12.cpp",
            "fg->SetFrameTimeDelta(renderMs)", "if (usable || fg->FrameGenerationContext()",
            "if (!usable || !fg->IsActive()", 4),
}
CASES += [f"{route}/{case}" for route in ROUTES for case in (
    "disabled", "effective-on", "raw-on", "enabled", "custom", "xefg", "format-pending", "held", "shutting-down",
)]
CASES += ["native/disabled-unleased", "native/cut-owner", "dx9/unpublished-chain"]
CASES += ["bridge/terminal-held", "bridge/terminal-held-wait-retry", "bridge/terminal-format",
          "bridge/terminal-format-off-retry", "native/terminal-format", "dx9/terminal-format",
          "bridge/missing-runtime", "bridge/missing-local-chain"]


def outer_paths(repo, driver, functions):
    for route, (path, timing, evaluate, after_evaluate, indent) in ROUTES.items():
        source = (repo / path).read_text()
        end_brace = "\n" + " " * indent + "}"
        start = source.index(end_brace, source.index(timing)) + len(end_brace)
        pre = source[start:source.index("FG_Constants constants {};", start)]
        start = source.index(evaluate, start)
        # Stop at the post-evaluation admission boundary. The bridge now checks
        # XeFG reader identity there; this Daniel lifecycle probe still executes
        # the complete, unchanged EvaluateState condition and call immediately before it.
        evaluate_body = source[start:source.index(after_evaluate, start)]
        functions.extend((pre, evaluate_body))
        driver = driver.replace(f"// @{route}_pre@", pre).replace(f"// @{route}_evaluate@", evaluate_body)
    return driver


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    fixture, functions = compose(repo)
    # Keep the current outer missing-guide block intact. All cases below own a
    # DLSSG object; reaching a XeFG/HUD continuation is an unexpected boundary.
    fixture = fixture.replace('struct Hudfix_Dx11{static void ResetCounters(){}};',
                              'struct Hudfix_Dx11{static void ResetCounters(){} static void PresentEnd(){std::abort();}};')
    fixture += '''
struct XeFG_Dx12 : DLSSG_Common {
    OwnedMutex Mutex;
    void SkipPresentAdmission(){std::abort();}
};
'''
    template = Path(__file__).with_name("daniel_idle24.cpp.in")
    boundary, driver = template.read_text().split("// @DRIVER@")
    fixture = fixture.replace("struct StreamlineProxy{", "struct BaseStreamlineProxy{", 1)
    fixture = fixture.replace("enum class FGInput{", boundary + "\nenum class FGInput{", 1)
    fixture = fixture.replace("struct DLSSG_Dx12:DLSSG_Common {",
                              "struct DLSSG_Dx12:DLSSG_Common { void* FrameGenerationContext();", 1)
    dx12 = (repo / "OptiScaler/framegen/dlssg/DLSSG_Dx12.cpp").read_text()
    context = function(dx12, "void* DLSSG_Dx12::FrameGenerationContext()")
    functions.append(context)
    fixture += "\n" + context + "\n"
    driver = outer_paths(repo, driver, functions)
    cpp = out / "daniel-idle.cpp"
    cpp.write_text(fixture + driver)
    binary = out / "daniel-idle"
    command = ["g++", "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Wno-unused-parameter",
               "-include", str(Path(__file__).resolve().parents[1] / "OptiScaler/diagnostics/HostProgress.h"),
               "-Wno-unused-variable", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
               "-fno-pie", "-no-pie", "-pthread", "-I" + str(repo / "OptiScaler"),
               "-I" + str(repo / "external/streamline"), "-I" + str(repo / "external/nvngx_dlss_sdk"),
               str(cpp), "-o", str(binary)]
    build = subprocess.run(command, text=True, capture_output=True)
    (out / "compile.log").write_text(build.stdout + build.stderr)
    if build.returncode:
        print(build.stderr)
    rows = []
    for name in CASES if build.returncode == 0 else []:
        try:
            run = subprocess.run([str(binary), name], text=True, capture_output=True, timeout=20,
                                 env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0", "LSAN_OPTIONS": "detect_leaks=0"})
            code, log = run.returncode, run.stdout + run.stderr
        except subprocess.TimeoutExpired:
            code, log = 124, "Timed out after 20 seconds.\n"
        (out / (name.replace("/", "-") + ".log")).write_text(log)
        rows.append({"case": name, "exit_code": code, "output": log})
        print(f"{name} exit={code}\n{log}", end="", flush=True)
    source_paths = ["OptiScaler/framegen/dlssg/" + name for name in
                    ("DLSSG_Common.cpp", "DLSSG_Common.h", "DLSSG_Dx12.cpp", "DLSSG_Dx12.h", "DanielOptionsCache.h")]
    source_paths += ["OptiScaler/framegen/IFGFeature.cpp", "tests/test_daniel_pending_retirement.py",
                     "tests/test_anr_guide_hold.py"]
    source_paths.extend(route[0] for route in ROUTES.values())
    passed = sum(row["exit_code"] == 0 for row in rows)
    report = {
        "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip(),
        "source_sha256": {name: sha256(repo / name) for name in source_paths},
        "runner_sha256": sha256(Path(__file__)), "template_sha256": sha256(template),
        "extracted_functions_sha256": hashlib.sha256("\n".join(functions).encode()).hexdigest(),
        "generated_cpp_sha256": sha256(cpp), "command": command, "compile_exit_code": build.returncode,
        "cases": rows, "passed": passed, "total": len(CASES),
        "scope": "Actual Common and D3D12 lifecycle/options/evaluation bodies plus the guide-loss and evaluation "
                 "decisions from the three final-image callers. Presentation prerequisites and SDK/resource "
                 "boundaries are modeled. No vendor DLL, GPU, game or FPS measurement.",
    }
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(build.returncode != 0 or passed != len(CASES))


if __name__ == "__main__":
    raise SystemExit(main())
