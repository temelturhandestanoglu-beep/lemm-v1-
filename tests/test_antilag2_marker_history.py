#!/usr/bin/env python3
"""Exercise exact AntiLag2 class and marker methods at the driver boundary.

The RED contract is deliberately narrower than complete FG classification:
the existing repeated-ID heuristic must not invent a prior observation or
borrow another AntiLag2 context's history. Explicit types remain authoritative.
No proprietary output order, Windows driver latency, or FPS result is inferred.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def without_includes(text):
    return "\n".join(line for line in text.splitlines()
                     if not line.startswith("#include") and not line.startswith("#pragma once"))


STUBS = r'''
#include <atomic>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <limits>
#include <mutex>
#include <optional>
#include <string>
#include <thread>
#include <utility>
#include <vector>
using HRESULT = long;
using HMODULE = void*;
constexpr HRESULT S_OK = 0;
#define __uuidof(...) 0
#define LOG_INFO(...)
#define LOG_WARN(...)
#define LOG_ERROR(...)
#define LOG_TRACE_LOWLATENCY(...)
struct ID3D12Device { void Release() {} };
struct IUnknown {
    ID3D12Device device;
    HRESULT QueryInterface(int, void** out) { *out = &device; return S_OK; }
};
HMODULE LoadLibraryA(const char*) { return reinterpret_cast<void*>(1); }
void FreeLibrary(HMODULE) {}
struct ScopedSkipVulkanHooks {};
namespace Amdxc64Hooks { bool giveGameAl2Proxy = true; }
enum class ForceReflex { InGame, ForceEnable, ForceDisable };
enum class LowLatencyMode { AntiLag2 };
struct State {
    uint64_t frameCount = 1;
    static State& Instance() { static State value; return value; }
};
struct DriverCall { const void* context; bool interpolated; };
static std::vector<DriverCall> calls;
static std::mutex driver_mutex;
static std::function<void()> driver_callback;
static HRESULT initialize_result = S_OK;
namespace AMD::AntiLag2DX12 {
struct Context { void* m_pAntiLagAPI = nullptr; };
HRESULT Initialize(Context* context, ID3D12Device*) {
    if (initialize_result == S_OK) context->m_pAntiLagAPI = context;
    return initialize_result;
}
HRESULT DeInitialize(Context* context) { context->m_pAntiLagAPI = nullptr; return S_OK; }
HRESULT Update(Context*, bool, int) { return S_OK; }
void SetFrameGenFrameType(Context* context, bool interpolated) {
    { std::scoped_lock lock(driver_mutex); calls.push_back({context, interpolated}); }
    if (driver_callback) driver_callback();
}
void MarkEndOfFrameRendering(Context*) {}
}
namespace AMD::AntiLag2DX11 {
struct Context { void* m_pAntiLagAPI = nullptr; };
HRESULT Initialize(Context* context) {
    if (initialize_result == S_OK) context->m_pAntiLagAPI = context;
    return initialize_result;
}
HRESULT DeInitialize(Context* context) { context->m_pAntiLagAPI = nullptr; return S_OK; }
HRESULT Update(Context*, bool, int) { return S_OK; }
}
'''


MAIN = r'''
static unsigned checks = 0, failures = 0;
static void Expect(bool condition, const char* label) {
    ++checks;
    if (!condition) { ++failures; std::printf("FAIL %s\n", label); }
}
static void Start(AntiLag2& owner, uint64_t id, std::optional<bool> supplied, bool want, const char* label) {
    const auto before = calls.size();
    owner.set_async_marker(nullptr, {id, MarkerType::OUT_OF_BAND_PRESENT_START, supplied});
    Expect(calls.size() == before + 1, "exactly one driver-frame-type call per present start");
    if (calls.size() == before + 1) {
        std::printf("driver id=%llu supplied=%d want=%d got=%d\n",
                    static_cast<unsigned long long>(id), supplied ? int(*supplied) : -1,
                    int(want), int(calls.back().interpolated));
        Expect(calls.back().interpolated == want, label);
    }
}
int main(int argc, char** argv) {
    const std::string test = argc > 1 ? argv[1] : "fresh_implicit";
    AntiLag2 first;
    if (test == "fresh_implicit" || test == "fresh_zero" || test == "fresh_max") {
        const uint64_t id = test == "fresh_zero" ? 0 : test == "fresh_max" ? UINT64_MAX : 100;
        Start(first, id, {}, false, "an unobserved ID is not a repetition");
    } else if (test == "new_context_reuses_id") {
        Start(first, 100, false, false, "explicit real type remains authoritative");
        AntiLag2 second;
        Start(second, 100, {}, false, "a new context cannot inherit another context's repeated ID");
    } else if (test == "interleaved_contexts") {
        Start(first, 100, false, false, "first context seeded with explicit real");
        AntiLag2 second;
        Start(second, 200, false, false, "second context seeded with explicit real");
        Start(first, 100, {}, true, "another context cannot erase this context's repeated ID");
        Start(second, 200, {}, true, "each context preserves its own prior ID");
    } else if (test == "same_context") {
        Start(first, 100, {}, false, "first ID has no predecessor");
        Start(first, 100, {}, true, "same-context repeated ID retains existing inference");
        Start(first, 101, {}, false, "changed ID is not repeated");
        Start(first, 101, {}, true, "new ID may repeat after one observation");
    } else if (test == "explicit_types") {
        Start(first, 100, true, true, "explicit generated first output stays generated");
        Start(first, 100, false, false, "explicit real overrides a repeated ID");
        Start(first, 101, true, true, "explicit generated overrides a changed ID");
    } else if (test == "stall") {
        first.set_marker(nullptr, {100, MarkerType::PRESENT_START});
        Start(first, 100, false, false, "explicit real seeds old ID");
        State::Instance().frameCount = 10;
        Start(first, 100, {}, false, "stalled game markers retain the existing false fallback");
        Start(first, 100, true, true, "explicit generated remains authoritative during a marker stall");
    } else if (test == "non_present_does_not_seed") {
        first.set_async_marker(nullptr, {100, MarkerType::OUT_OF_BAND_PRESENT_END});
        first.set_async_marker(nullptr, {100, MarkerType::OUT_OF_BAND_RENDERSUBMIT_START});
        Expect(calls.empty(), "non-present-start markers do not call the frame-type driver API");
        Start(first, 100, {}, false, "non-present-start markers cannot manufacture a prior present");
    } else if (test == "same_object_lifecycle" || test == "failed_init_history" || test == "lifecycle_stall_reset") {
        IUnknown device;
        Expect(first.init(&device), "initial context starts successfully");
        Start(first, 100, false, false, "old context has a known real frame");
        first.set_marker(nullptr, {100, MarkerType::PRESENT_START});
        if (test == "lifecycle_stall_reset") State::Instance().frameCount = 100;
        first.deinit();
        if (test == "failed_init_history") {
            initialize_result = -1;
            Expect(!first.init(&device), "failed API init remains a failure");
            initialize_result = S_OK;
        }
        Expect(first.init(&device), "the same object can start a new context");
        Start(first, 100, {}, false, "a new API context has no preceding present");
        Start(first, 100, {}, true, "new context does not inherit old stalled-marker state");
        first.deinit();
    } else if (test == "duplicate_live_init") {
        IUnknown device;
        Expect(first.init(&device), "initial context starts successfully");
        Start(first, 100, false, false, "live context has a known real frame");
        Expect(!first.init(&device), "duplicate live-context init stays rejected");
        Start(first, 100, {}, true, "rejected duplicate init preserves the live context's history");
        first.deinit();
    } else if (test == "concurrent_same_context") {
        Start(first, 100, false, false, "known frame seeds the shared context");
        calls.clear();
        auto run = [&] {
            for (int i = 0; i < 10000; ++i)
                first.set_async_marker(nullptr, {100, MarkerType::OUT_OF_BAND_PRESENT_START});
        };
        std::thread a(run), b(run);
        a.join(); b.join();
        Expect(calls.size() == 20000, "each concurrent marker makes one driver call");
        Expect(std::all_of(calls.begin(), calls.end(), [](const auto& c) { return c.interpolated; }),
               "a constant same-context ID remains repeated under concurrent calls");
    } else if (test == "driver_reentry") {
        Start(first, 100, false, false, "known frame seeds the context");
        const auto before = calls.size();
        bool nested = false;
        driver_callback = [&] {
            if (!nested) {
                nested = true;
                first.set_async_marker(nullptr, {101, MarkerType::OUT_OF_BAND_PRESENT_START, true});
            }
        };
        first.set_async_marker(nullptr, {101, MarkerType::OUT_OF_BAND_PRESENT_START, false});
        driver_callback = {};
        Expect(calls.size() == before + 2, "driver reentry finishes without holding the history mutex");
        Expect(!calls[before].interpolated && calls[before + 1].interpolated,
               "reentrant explicit real and generated types retain their own values");
    } else return 2;
    std::printf("RESULT case=%s checks=%u failures=%u GPU=false FPS=false\n", test.c_str(), checks, failures);
    return failures ? 1 : 0;
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", action="append", dest="cases")
    parser.add_argument("--sanitizer", choices=("undefined", "thread"), default="undefined")
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    paths = {
        "base": "OptiScaler/low_latency/low_latency_tech/low_latency_tech.h",
        "header": "OptiScaler/low_latency/low_latency_tech/ll_antilag2.h",
        "source": "OptiScaler/low_latency/low_latency_tech/ll_antilag2.cpp",
    }
    sources = {name: (repo / path).read_text() for name, path in paths.items()}
    fragments = {
        "base": without_includes(sources["base"]),
        "header": without_includes(sources["header"]),
        "implementation": without_includes(sources["source"]),
    }
    cpp, binary = out / "fixture.cpp", out / "fixture"
    cpp.write_text(STUBS + "\n" + "\n\n".join(fragments.values()) + "\n" + MAIN)
    command = ["g++", "-std=c++20", "-O1", "-g", "-fsanitize=" + args.sanitizer, "-fno-sanitize-recover=all", "-pthread", str(cpp), "-o", str(binary)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(compiled.stdout + compiled.stderr)
    cases = args.cases or ["fresh_implicit", "fresh_zero", "fresh_max", "new_context_reuses_id",
                           "interleaved_contexts", "same_context", "explicit_types", "stall", "non_present_does_not_seed",
                           "same_object_lifecycle", "failed_init_history", "lifecycle_stall_reset", "duplicate_live_init",
                           "concurrent_same_context", "driver_reentry"]
    results = {}
    if compiled.returncode == 0:
        for case in cases:
            try:
                ran = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=15)
            except subprocess.TimeoutExpired:
                ran = subprocess.CompletedProcess([str(binary), case], 124, "", "fixture timed out (possible driver reentry deadlock)\n")
            summary = ran.stdout + ran.stderr
            (out / (case + ".log")).write_text(summary)
            results[case] = {"exit_code": ran.returncode, "summary": summary.strip()}
            print(("PASS " if ran.returncode == 0 else "FAIL ") + case)
    else:
        print(compiled.stdout + compiled.stderr)
    report = {
        "passed": compiled.returncode == 0 and bool(results) and all(r["exit_code"] == 0 for r in results.values()),
        "compile_exit_code": compiled.returncode,
        "command": command,
        "cases": results,
        "source_sha256": {paths[name]: hashlib.sha256(text.encode()).hexdigest() for name, text in sources.items()},
        "fragment_sha256": {name: hashlib.sha256(text.encode()).hexdigest() for name, text in fragments.items()},
        "gpu_executed": False,
        "limits": ["No assumption about actual proprietary output order is validated.",
                   "The existing repeated-ID inference is tested only for initialization and owner isolation.",
                   "Windows/SDK calls are controlled doubles; physical driver timings, image quality and FPS are not exercised.",
                   "State::frameCount stays constant during concurrency tests; its wider synchronization is not tested."],
    }
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
