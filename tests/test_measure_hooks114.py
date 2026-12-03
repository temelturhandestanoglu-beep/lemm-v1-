#!/usr/bin/env python3
"""Exercise C2's three real production counter hooks on CPU.

LegacyGuideSafety.h and LemmylevniMeasure.h are included unchanged. Compiler
function-entry instrumentation observes the real Count entry before the real
Counter::Record changes its totals. The complete cut-admission block and Watch
body are extracted verbatim; only rendering, OS time/sleep and log boundaries
are controlled. Watch uses the real TrySnapshot publication/read implementation.
No admission, watchdog or counter algorithm is recreated in the fixture.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


ADMISSION_CASES = (
    "admission-no-frame", "admission-pending-first", "admission-pending-throttled",
    "admission-pending-repeat-frame", "admission-pending-log-boundary",
    "admission-pending-priority", "admission-delayed-first", "admission-delayed-throttled",
    "admission-delayed-ineligible-usable", "admission-withheld-first", "admission-withheld-throttled",
    "admission-ready", "admission-eligible-no-fg", "admission-ineligible-fg",
    "admission-duplicate-reason-change", "admission-active-count", "measure-default-off-count",
)
CUT_CASES = (
    "cut-ready", "cut-ready-suppressed-log", "cut-late-fence", "cut-late-readback",
    "cut-producer-ready", "cut-producer-late", "cut-current-scene", "cut-foreign-scene",
    "cut-not-ordered", "cut-not-f5", "cut-unproven", "cut-active-ready", "cut-removed-fence",
)
STALL_CASES = (
    "stall-no-present", "stall-below-threshold", "stall-snapshot-onset", "stall-unavailable-onset",
    "stall-snapshot-held", "stall-unavailable-held", "stall-snapshot-recovered",
    "stall-unavailable-recovered", "stall-snapshot-second-onset", "stall-unavailable-second-onset",
    "stall-active-onset", "stall-recovery-without-onset",
)
CASES = ADMISSION_CASES + CUT_CASES + STALL_CASES
PATHS = (
    "OptiScaler/telemetry/LemmylevniMeasure.h",
    "OptiScaler/dlssnr/amd/LegacyGuideSafety.h",
    "OptiScaler/dlssnr/backend/LegacyFrameHistory.h",
    "OptiScaler/framegen/lifecycle/FrameBundle.h",
    "OptiScaler/dlssnr/amd/PresentExperimental.h",
    "OptiScaler/menu/LemmylevniStall.h",
    "OptiScaler/diagnostics/TrySnapshot.h",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def block_end(source, marker):
    """Find a complete production block without counting comments/string braces."""
    if source.count(marker) != 1:
        raise ValueError("Expected one production extraction anchor: " + marker)
    masked = re.sub(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'',
                    lambda match: " " * len(match.group()), source)
    start = source.index(marker)
    opening = masked.index("{", start)
    depth = 1
    end = opening + 1
    while depth and end < len(source):
        depth += (masked[end] == "{") - (masked[end] == "}")
        end += 1
    if depth:
        raise ValueError("Unterminated production extraction: " + marker)
    return start, end


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--compiler", default="c++")
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if (out / "results.json").exists():
        parser.error("Use a fresh evidence directory; results.json already exists")
    out.mkdir(parents=True, exist_ok=True)
    paths = {name: (repo / name).read_bytes() for name in PATHS}
    present = paths["OptiScaler/dlssnr/amd/PresentExperimental.h"].decode()
    ordered_block = "        if(orderedFg && useF5 && motionSubmissionProven) {"
    if ordered_block not in present:
        # 1.1.7.3: currentCutReady is declared before the completion wait; the DX12 ordered
        # path reads its cut there, so this F5 cut block excludes it. Same counting body.
        ordered_block = "        if(orderedFg && useF5 && motionSubmissionProven && !dx12OrderedGuides) {"
        cut_start = present.index("        // An older completed sample retains its own identity")
    else:
        cut_start = present.index("        bool currentCutReady=false;")
    _, cut_end = block_end(present, ordered_block)
    if cut_end <= cut_start:
        raise ValueError("Cut-admission anchors are out of order")
    cut = present[cut_start:cut_end]
    stall = paths["OptiScaler/menu/LemmylevniStall.h"].decode()
    _, watch_end = block_end(stall, "inline void Watch()")
    watch = stall[stall.index("namespace Lemmylevni::Stall"):watch_end] + "\n}\n"
    template_path = Path(__file__).with_name("measure_hooks114.cpp.in")
    template = template_path.read_text()
    unit = template.replace("// @@CUT_BLOCK@@", cut).replace("// @@STALL_WATCH@@", watch)
    unit_path, binary = out / "measure_hooks114.cpp", out / "measure_hooks114"
    unit_path.write_text(unit)
    (out / "cut-block.cpp").write_text(cut + "\n")
    (out / "stall-watch.cpp").write_text(watch)
    command = [args.compiler, "-std=c++20", "-O0", "-g", "-fno-inline", "-finstrument-functions",
               "-pthread", "-I", str(repo), "-I", str(repo / "OptiScaler"),
               str(unit_path), "-o", str(binary)]
    built = subprocess.run(command, capture_output=True, text=True, timeout=90)
    (out / "build.stdout").write_text(built.stdout)
    (out / "build.stderr").write_text(built.stderr)
    result = dict(
        schema=1, passed=False, expected_cases=len(CASES), cases=[],
        source_commit=subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip(),
        source_sha256={name: digest(data) for name, data in paths.items()},
        test_sha256={Path(__file__).name: digest(Path(__file__).read_bytes()),
                     template_path.name: digest(template_path.read_bytes())},
        extraction_sha256={"cut_block": digest(cut.encode()), "stall_watch": digest(watch.encode()),
                           "compiled_unit": digest(unit.encode())},
        build=dict(command=command, exit_code=built.returncode),
        instrumentation="GCC/Clang function-entry observer on the unchanged real Measure::Count",
        controlled_boundaries=["cut queue/fence/readback", "cut/log-throttle return", "Sleep/clock/Win32", "log sink"],
        windows_executed=False, physical_gpu_executed=False,
    )
    if built.returncode == 0:
        for name in CASES:
            run = subprocess.run([str(binary), name], capture_output=True, text=True, timeout=10)
            (out / (name + ".stdout")).write_text(run.stdout)
            (out / (name + ".stderr")).write_text(run.stderr)
            try:
                row = json.loads(run.stdout)
            except (ValueError, TypeError):
                row = dict(name=name, passed=False, errors=["No valid fixture JSON"], stdout=run.stdout)
            row["exit_code"] = run.returncode
            row["passed"] = row.get("passed") is True and run.returncode == 0
            result["cases"].append(row)
    else:
        result["cases"] = [dict(name=name, passed=False, executed=False,
                                errors=["Production fixture did not compile"]) for name in CASES]
    result["source_unchanged"] = all((repo / name).read_bytes() == data for name, data in paths.items())
    result["passed_cases"] = sum(row["passed"] for row in result["cases"])
    result["failed_cases"] = len(result["cases"]) - result["passed_cases"]
    result["passed"] = result["source_unchanged"] and built.returncode == 0 and result["failed_cases"] == 0
    (out / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: result[key] for key in ("passed", "expected_cases", "passed_cases", "failed_cases",
                                                  "source_unchanged")}, ensure_ascii=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
