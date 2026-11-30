#!/usr/bin/env python3
"""Reproduce C2 specification integration conflicts; not C2 acceptance evidence.

Production telemetry is included unchanged. Production CustomOptional, the
telemetry default, the menu option read, and the checkbox/SetEnabled statements
are extracted unchanged. Only the no-click ImGui boundary is doubled.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


CPP = r'''#include <concepts>
#include <cstdint>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <string>
#include <utility>
#include "telemetry/MfgTelemetry.h"

// Exact production configuration type; platform-only Config includes omitted.
// @OPTIONAL@

struct ConfigFragment {
// @DEFAULT@
};

namespace ImGui {
unsigned checkboxCalls = 0;
bool Checkbox(const char* label, bool*) {
    if (std::string(label) != "Telemetriyi etkinleştir##LemmyTelemetry")
        throw std::runtime_error("unexpected checkbox boundary");
    ++checkboxCalls;
    return false; // No user toggle after the measurement-start click.
}
}

bool ExistingMenuSwitch(bool& enabled) {
    using namespace Lemmylevni::Telemetry;
// @MENU_SWITCH@
    return changed;
}

int main() {
    namespace T = Lemmylevni::Telemetry;
    ConfigFragment config;
    struct { ConfigFragment* config; } ctx{&config};
    const bool previousTelemetry = config.MfgTelemetryEnabled.value_or_default();
    T::SetEnabled(previousTelemetry);

    // Literal telemetry action specified for C2 Start. No new Measure code exists.
    T::SetEnabled(true);
    const bool afterStart = T::For(T::Route::Native).Enabled();

    // Actual menu configuration read followed by its actual switch statements.
// @MENU_READ@
    const bool menuReadValue = enabled;
    const bool menuChanged = ExistingMenuSwitch(enabled);
    const bool afterMenu = T::For(T::Route::Native).Enabled();

    // Independent second reproduction: accepted real Recorder events, then the
    // specified restore-before-summary-read ordering with the default false.
    T::SetEnabled(true);
    auto& recorder = T::For(T::Route::Native);
    constexpr std::uintptr_t context = 0xc2114;
    recorder.SetContext(context);
    recorder.SetCounts(context, 2, 2, 2);
    recorder.Present(context, 100.0, true, true, 2, true, true, 0);
    recorder.Present(context, 250.0, true, true, 2, true, true, 0);
    const auto beforeRestore = recorder.Read(250.0);
    T::SetEnabled(previousTelemetry);
    const auto afterRestore = recorder.Read(250.0);
    // A re-enabled read proves Clear erased events, rather than merely hiding them.
    T::SetEnabled(true);
    const auto afterReenable = recorder.Read(250.0);
    T::SetEnabled(previousTelemetry);

    const bool menuConflict = !previousTelemetry && afterStart && !menuReadValue &&
        !menuChanged && ImGui::checkboxCalls == 1 && !afterMenu;
    const bool restoreConflict = beforeRestore.enabled && beforeRestore.sampleCount == 2 &&
        beforeRestore.gameFps.known && beforeRestore.sdkQueuedRatio.known &&
        !afterRestore.enabled && afterRestore.sampleCount == 0 && !afterRestore.gameFps.known &&
        afterReenable.enabled && afterReenable.sampleCount == 0;
    std::cout << std::boolalpha
        << "{\n  \"default_config_enabled\": " << previousTelemetry
        << ",\n  \"menu_conflict\": {\"after_spec_start\": " << afterStart
        << ", \"production_menu_read\": " << menuReadValue
        << ", \"checkbox_calls\": " << ImGui::checkboxCalls
        << ", \"checkbox_changed\": " << menuChanged
        << ", \"after_existing_menu\": " << afterMenu
        << ", \"reproduced\": " << menuConflict << "},\n"
        << "  \"finish_restore_conflict\": {\"before_enabled\": " << beforeRestore.enabled
        << ", \"sample_count_before\": " << beforeRestore.sampleCount
        << ", \"game_fps_known_before\": " << beforeRestore.gameFps.known
        << ", \"game_fps_before\": " << beforeRestore.gameFps.value
        << ", \"sdk_ratio_known_before\": " << beforeRestore.sdkQueuedRatio.known
        << ", \"sdk_ratio_before\": " << beforeRestore.sdkQueuedRatio.value
        << ", \"after_enabled\": " << afterRestore.enabled
        << ", \"sample_count_after\": " << afterRestore.sampleCount
        << ", \"game_fps_known_after\": " << afterRestore.gameFps.known
        << ", \"sample_count_after_reenable\": " << afterReenable.sampleCount
        << ", \"reproduced\": " << restoreConflict << "},\n"
        << "  \"both_conflicts_reproduced\": " << (menuConflict && restoreConflict) << "\n}\n";
    return menuConflict && restoreConflict ? 0 : 1;
}
'''


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    args = parser.parse_args()
    repo = args.repo.resolve()
    out = Path(__file__).resolve().parent
    names = ["OptiScaler/Config.h", "OptiScaler/menu/menu_common.cpp",
             "OptiScaler/menu/MfgTelemetryMenu.h", "OptiScaler/telemetry/MfgTelemetry.h",
             "OptiScaler/telemetry/GpuTimingPlan.h", "OptiScaler/telemetry/ModelIdentity.h",
             "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h"]
    sources = {name: (repo / name).read_bytes() for name in names}
    fragments = {}

    def exact(label: str, path: str, begin: bytes, end: bytes | None = None) -> None:
        data = sources[path]
        if data.count(begin) != 1:
            raise RuntimeError(f"Expected unique extraction start: {label}")
        start = data.index(begin)
        stop = start + len(begin) if end is None else data.index(end, start)
        body = data[start:stop]
        fragments[label] = dict(source=path, byte_start=start, byte_end=stop,
                                first_line=data[:start].count(b"\n") + 1,
                                last_line=data[:stop].count(b"\n") + 1,
                                sha256=sha(body), bytes=len(body))
        (out / f"fragment-{label.lower()}.txt").write_bytes(body)
        nonlocal unit
        token = f"// @{label}@".encode()
        if unit.count(token) != 1:
            raise RuntimeError(f"Expected unique fixture token: {label}")
        unit = unit.replace(token, body)
        if body not in unit:
            raise RuntimeError(f"Source fragment changed: {label}")

    unit = CPP.encode()
    exact("OPTIONAL", "OptiScaler/Config.h", b"enum HasDefaultValue\n",
          b"constexpr inline int UnboundKey")
    exact("DEFAULT", "OptiScaler/Config.h",
          b"    CustomOptional<bool> MfgTelemetryEnabled { false };")
    exact("MENU_READ", "OptiScaler/menu/menu_common.cpp",
          b"            bool enabled = ctx.config->MfgTelemetryEnabled.value_or_default();")
    exact("MENU_SWITCH", "OptiScaler/menu/MfgTelemetryMenu.h",
          b'    const bool changed = ImGui::Checkbox("Telemetriyi etkinle\xc5\x9ftir##LemmyTelemetry", &enabled);',
          b"    if (!enabled) {")
    if re.search(rb"// @[A-Z_]+@", unit):
        raise RuntimeError("Unfilled fixture token")
    cpp, binary = out / "c2-preflight.cpp", out / "c2-preflight"
    cpp.write_bytes(unit)
    command = ["c++", "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
               "-fsanitize=undefined", "-fno-sanitize-recover=all", "-pthread",
               "-MMD", "-MF", str(out / "dependencies.d"),
               "-I" + str(repo / "OptiScaler"), str(cpp), "-o", str(binary)]
    build = subprocess.run(command, capture_output=True, text=True, timeout=60)
    (out / "compile.log").write_text(build.stdout + build.stderr)
    run = None
    observed = None
    if build.returncode == 0:
        run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=10)
        (out / "run.log").write_text(run.stdout + run.stderr)
        if run.returncode == 0:
            observed = json.loads(run.stdout)
    unchanged = all((repo / name).read_bytes() == data for name, data in sources.items())
    report = dict(
        purpose="C2 literal-plan incompatibility reproduction; not new Measure implementation or acceptance GREEN",
        production_algorithm="Unchanged MfgTelemetry.h with real dependency headers; exact source fragments",
        boundary_doubles=["ImGui::Checkbox: no click, no bool mutation, returns false"],
        spec_actions=["Start: Telemetry::SetEnabled(true)",
                      "Finish: Telemetry::SetEnabled(previousTelemetry) before snapshot Read"],
        compile_command=command, compile_exit_code=build.returncode,
        run_exit_code=None if run is None else run.returncode,
        expected_bug_evidence_passed=bool(run is not None and run.returncode == 0 and unchanged),
        c2_acceptance_green=False, production_modified=False,
        windows_executed=False, gpu_executed=False,
        sources_unchanged=unchanged, observations=observed,
        source_files=[dict(path=name, sha256=sha(data), bytes=len(data)) for name, data in sources.items()],
        source_fragments=fragments,
        generated_cpp_sha256=sha(unit),
    )
    (out / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ["compile_exit_code", "run_exit_code", "expected_bug_evidence_passed",
                                          "c2_acceptance_green", "sources_unchanged", "observations"]}, indent=2))
    return int(not report["expected_bug_evidence_passed"])


if __name__ == "__main__":
    raise SystemExit(main())
