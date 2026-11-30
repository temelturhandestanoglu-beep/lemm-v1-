#!/usr/bin/env python3
"""C1 acceptance: execute unchanged production NR admission/wait bodies on CPU.

The synthetic clock and OS/D3D completion boundaries make waits deterministic.
FramePacing, MotionEvidence::RemainingMs, CustomOptional, integer parsing,
configuration statements, WaitForFrame, WaitForPost and TimedOut are production
code. No copy of the scheduling/classification algorithm exists in this fixture.
Unaffected FG/opt-in event sequences and cap=4000 behavior are compared against
the exact 1.1.3 source, including a pending job exceeding the old 4000 ms wait.
This does not execute Windows, a GPU, an SDK, Present or a game.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

BASE = "89d2bd934c325ad486161dc25aedabfd2e3c32d0"
PRODUCTION = "OptiScaler/dlssnr/amd/PresentExperimental.h"
SOURCE_PATHS = (PRODUCTION, "OptiScaler/Config.h", "OptiScaler/Config.cpp",
                "OptiScaler/telemetry/NrContinuity.h")
SHARED_HEADERS = ("OptiScaler/telemetry/FramePacing.h", "OptiScaler/telemetry/FrameProvenance.h",
                  "OptiScaler/dlssnr/amd/MotionEvidence.h", "OptiScaler/diagnostics/HostProgress.h")
CASES = ("nr-300ms", "post-300ms", "shared-main-post", "shared-start-deadline",
         "long-4500ms", "cap4000-timeout", "runtime-low-clamp", "runtime-high-clamp",
         "config-missing", "config-low", "config-high", "config-roundtrip")


def block(text, marker):
    start = text.index(marker)
    opening = text.index("{", start)
    end, depth = opening + 1, 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def read_source(repo, ref=None):
    def read(path):
        if ref:
            return subprocess.check_output(["git", "-C", str(repo), "show", f"{ref}:{path}"]).decode()
        return (repo / path).read_text()
    return {path: read(path) for path in SOURCE_PATHS + SHARED_HEADERS}


def declaration(text, name):
    found = re.search(r"CustomOptional<[^;\n]+>\s+" + re.escape(name) + r"\s*\{[^;]+;", text)
    return found.group() if found else ""


def sections(source):
    present, config_h, config_cpp, continuity = (source[path] for path in SOURCE_PATHS)
    first = present.index("        cutDeadline=orderedFg && ")
    last = present.index("        const bool useLayers=", first)
    read_first = config_cpp.index('            if(auto value=readInt("DlssNr","NrQueueBudgetMs")')
    read_last = config_cpp.index('            if (auto profile = readInt("DlssNr", "Foveation")', read_first)
    cap = declaration(config_h, "NrPresentWaitCapMs")
    busy = re.search(r"ULONGLONG\s+nrOnlyBusySince\s*=\s*0\s*;", present)
    save = re.search(r'ini\.SetValue\("DlssNr",\s*"NrPresentWaitCapMs",[^;]+;', config_cpp)
    return {
        "OPTIONAL": block(config_h, "enum HasDefaultValue") + ";\n" +
                    block(config_h, "template <class T, HasDefaultValue defaultState = WithDefault> class CustomOptional") + ";",
        "GET_INT_VALUE": block(config_cpp, "std::string GetIntValue(std::optional<int> value)"),
        "QUEUE_DECL": declaration(config_h, "NrQueueBudgetMs"),
        # The absent field is a baseline input boundary, with the established
        # 4000 ms policy; baseline production code never reads this placeholder.
        "CAP_DECL": cap or "CustomOptional<int> NrPresentWaitCapMs { 4000 };",
        "FLOW_DECL": declaration(config_h, "LegacyFlowEngine"),
        "AUTO_DECL": declaration(config_h, "F5AutoFfxPercent"),
        "CONFIG_READ": config_cpp[read_first:read_last],
        "CONFIG_SAVE": save.group() if save else "// No cap save statement in this source.",
        "READ_INT": block(config_cpp, "std::optional<int> Config::readInt("),
        "OUTCOME": block(continuity, "enum class Outcome") + ";",
        "ELAPSED": block(continuity, "inline std::uint64_t ElapsedUs("),
        "CPU_SPAN": block(continuity, "struct CpuSpan") + ";",
        "OBSERVATION": block(continuity, "struct Observation") + ";",
        "BUSY_SINCE": busy.group() if busy else "// No persistent cap timer in the baseline.",
        "BUSY_GET": "return nrOnlyBusySince;" if busy else "return 0;",
        "WAIT_POST": block(present, "    bool WaitForPost("),
        "WAIT_FRAME": block(present, "    bool WaitForFrame("),
        "TIMEOUT": block(present, "    void TimedOut("),
        "ADMISSION": present[first:last],
    }, bool(cap)


def build(repo, directory, source, compiler):
    directory.mkdir(parents=True)
    parts, has_cap = sections(source)
    measure = repo / "OptiScaler/telemetry/LemmylevniMeasure.h"
    parts["MEASURE_INCLUDE"] = '#include "telemetry/LemmylevniMeasure.h"' if measure.exists() else ""
    from f5_auto_ffx_fixture import render
    fixture = render(Path(__file__).with_name("nr_present_cap114.cpp.in").read_text(), source[PRODUCTION])
    fixture = f"#define HAS_CAP_CONFIG {str(has_cap).lower()}\n" + fixture
    for name, body in parts.items():
        fixture = fixture.replace("// @@" + name + "@@", body)
    if "@@" in fixture:
        raise RuntimeError("Unexpanded fixture section")
    unit, executable = directory / "replay.cpp", directory / "replay"
    unit.write_text(fixture)
    command = [compiler, "-std=c++20", "-O1", "-g", "-fsanitize=undefined",
               "-fno-sanitize-recover=all", "-I" + str(repo / "OptiScaler"),
               "-I" + str(repo / "external/simpleini"), str(unit), "-o", str(executable)]
    compiled = subprocess.run(command, text=True, capture_output=True)
    (directory / "compile.log").write_text(compiled.stdout + compiled.stderr)
    (directory / "extracted-sections.json").write_text(json.dumps(parts, ensure_ascii=False, indent=2) + "\n")
    return executable, {"command": command, "exit_code": compiled.returncode,
                        "source_sha256": {p: hashlib.sha256(s.encode()).hexdigest() for p, s in source.items()},
                        "has_cap_config": has_cap,
                        "log": str(directory / "compile.log")}


def execute(executable, arguments):
    result = subprocess.run([str(executable), *map(str, arguments)], text=True, capture_output=True, timeout=10)
    try:
        observed = json.loads(result.stdout)
    except json.JSONDecodeError:
        observed = None
    return {"exit_code": result.returncode, "observed": observed,
            "stderr": result.stderr, "stdout": result.stdout if observed is None else ""}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--baseline-ref", default=BASE)
    parser.add_argument("--compiler", default="c++")
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    current, baseline = read_source(repo), read_source(repo, args.baseline_ref)
    # Both binaries include these exact real dependencies. Refuse a comparison
    # if the supposedly unchanged production dependency itself has changed.
    changed = [path for path in SHARED_HEADERS if current[path] != baseline[path]]
    if changed:
        raise RuntimeError("Shared production dependencies changed: " + ", ".join(changed))
    current_exe, current_build = build(repo, out / "current", current, args.compiler)
    baseline_exe, baseline_build = build(repo, out / "baseline", baseline, args.compiler)
    builds_pass = current_build["exit_code"] == baseline_build["exit_code"] == 0
    cases, comparisons = [], []
    if builds_pass:
        for name in CASES:
            result = execute(current_exe, [name])
            cases.append({"case": name, "passed": result["exit_code"] == 0, **result})
            print(name, "PASS" if not result["exit_code"] else "FAIL", (result["observed"] or {}).get("failure", ""))
        matrix = []
        for budget in (-1, *range(17)):
            for flow in (0, 1):
                for main, post, elapsed in ((300, -1, 0), (80, 150, 5)):
                    matrix.append(("fg-unchanged", ["trace", 1, budget, 100, main, post, elapsed, flow, 1]))
        for budget in range(17):
            for main, post, elapsed in ((300, -1, 0), (80, 150, 5), (0, 0, 0)):
                matrix.append(("optin-unchanged", ["trace", 0, budget, 100, main, post, elapsed, 0, 0]))
        # Independent old-policy behavioral parity, separate from the explicit
        # cap4000 first-call Timeout assertion above. It must fail on Busy.
        for main, post in ((300, -1), (9000, -1), (80, 150)):
            matrix.append(("cap4000-parity", ["trace", 0, -1, 4000, main, post, 0, 0, 0]))
        for group, arguments in matrix:
            left, right = execute(current_exe, arguments), execute(baseline_exe, arguments)
            same = left["exit_code"] == right["exit_code"] == 0 and left["observed"] == right["observed"]
            comparisons.append({"group": group, "arguments": arguments, "passed": same,
                                "current": left, "baseline": right})
        for group in ("fg-unchanged", "optin-unchanged", "cap4000-parity"):
            group_rows = [r for r in comparisons if r["group"] == group]
            print(group, sum(r["passed"] for r in group_rows), "/", len(group_rows))
    else:
        for build_report in (current_build, baseline_build):
            if build_report["exit_code"]:
                print(Path(build_report["log"]).read_text(), file=sys.stderr)
    unchanged = all((repo / p).read_text() == text for p, text in current.items())
    passed = builds_pass and unchanged and all(r["passed"] for r in cases + comparisons)
    report = {"passed": passed, "builds": {"current": current_build, "baseline": baseline_build},
              "baseline_ref": args.baseline_ref, "cases": cases, "comparisons": comparisons,
              "cases_passed": sum(r["passed"] for r in cases), "cases_failed": sum(not r["passed"] for r in cases),
              "comparisons_passed": sum(r["passed"] for r in comparisons),
              "comparisons_failed": sum(not r["passed"] for r in comparisons),
              "source_unchanged": unchanged, "windows_executed": False, "gpu_executed": False,
              "sdk_executed": False, "game_executed": False,
              "scope": __doc__, "boundary_note": "INI string retrieval, clocks, Win32 events and D3D fences are controlled; no wait/classify algorithm replacement."}
    (out / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
