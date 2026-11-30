#!/usr/bin/env python3
"""Exercise production PrepareGuides, reset and F5 worker ownership against controlled D3D/Win32 boundaries."""
import argparse
import configparser
import json
import os
from pathlib import Path
import subprocess

from test_present_guide_safety import block

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
AMD = ROOT / "OptiScaler/dlssnr/amd"
CASES = ["explicit_ffx_control", "native_control", "blocked_init_keeps_warm_ffx_presenting",
         "blocked_init_with_cold_ffx_returns_invalid_guides"]
LIFETIME_CASES = ["one_adoption_after_warm_ffx", "one_adoption_after_no_provider", "soft_reset_preserves_pending",
                  "unsent_recording_retires_after_adoption", "cancel_to_ffx", "cancel_to_native", "hard_reset",
                  "source_change", "generation_change", "device_change", "two_contexts_share_permit",
                  "destruction_while_blocked", "failed_ffx_is_not_a_fallback", "module_failure", "thread_failure",
                  "init_failure", "init_exception", "explicit_reselection_retries", "failure_keeps_warm_ffx",
                  "hard_reset_completed_unpolled_preserves_last_error", "ticket_allocation_fails_once",
                  "ticket_allocation_fails_twice", "failed_status_allocation", "failed_log_allocation",
                  "adoption_before_worker_exit"]


def preparation_source(root):
    amd = root / "OptiScaler/dlssnr/amd"
    header = (amd / "F5LegacyFlow.h").read_text()
    if "class F5Preparation {" not in header:
        return ""
    cpp = (amd / "F5LegacyFlow.cpp").read_text()
    end = block(cpp, "F5Preparation::State F5Preparation::PollOrStart(")
    start = cpp.rindex("namespace {", 0, cpp.index("std::atomic_bool f5InitInFlight"))
    return block(header, "class F5Preparation {") + ";\n" + cpp[start:cpp.index(end)] + end


def immediate_preparation(root, device_type):
    """Run the real ownership code with a worker already finished when CreateThread returns.
    Legacy fixtures isolate post-adoption safety, resets and driver call ordering.
    The HF6 fixture exercises actual overlap and reference ownership.
    """
    worker = preparation_source(root)
    if not worker:  # --repo can point the S9 reproduction at a pre-HF6 checkout.
        return "struct F5Preparation {enum class State {Idle, Failed};};"
    platform = r'''#define HAS_F5_PREPARATION
namespace DeterministicF5 {
inline unsigned GetLastError(){return 0;}
using ID3D12Device = @DEVICE@;
using HMODULE = void*;
using LPCWSTR = const wchar_t*;
using DWORD = unsigned;
#ifndef WINAPI
#define WINAPI
#endif
constexpr unsigned GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS = 4;
inline bool GetModuleHandleExW(unsigned, LPCWSTR, HMODULE* h){ *h=reinterpret_cast<void*>(1); return true; }
inline void FreeLibrary(HMODULE){}
inline void FreeLibraryAndExitThread(HMODULE,DWORD){}
inline void CloseHandle(void*){}
inline void* CreateThread(void*,unsigned,DWORD(WINAPI *run)(void*),void* argument,unsigned,void*){
    run(argument);
    return reinterpret_cast<void*>(2);
}
template<class T> struct ComPtr {
    T* value=nullptr;
    ComPtr& operator=(T* p){value=p;return *this;}
    T* Get()const{return value;}
};
@WORKER@
}
using DeterministicF5::F5Preparation;'''
    return platform.replace("@DEVICE@", device_type).replace("@WORKER@", worker)


def source():
    context = (AMD / "PresentExperimental.h").read_text()
    win = (TESTS / "host_progress_win_boundary/prepare.cpp.in").read_text()
    resources = win[win.index("struct Device;"):win.index("struct F5LegacyFlow{")]
    resources = resources.replace("bool motionStride=true;", "std::atomic<int> refs{0}; void AddRef(){++refs;} void Release(){--refs;SetLastError(95);} bool motionStride=true;")
    worker = preparation_source(ROOT)
    fields = ""
    status = frame_status = ""
    if worker:
        status = block(context, "    std::string GuideMotionStatus(")
        a = context.index("        if (!stopped)", context.index("        PublishGuideEstimate(motionSubmissionProven,"))
        b = context.index("        if (stopped) observation.outcome", a)
        frame_status = context[a:b]
        worker = "#define TEST_BACKGROUND_PREPARATION\n" + worker
        fields = context[context.index("    F5Preparation f5Preparation;"):context.index("    FlowContinuity flowContinuity;")]
    fixture = (TESTS / "f5_preparation_hf6_fixture.cpp.in").read_text()
    sections = {"RESOURCES": resources, "PREPARATION": worker, "FIELDS": fields, "STATUS": status, "FRAME_STATUS": frame_status,
                "PREPARE": block(context, "    GuideFrame PrepareGuides("),
                "COPY_NATIVE": block(context, "    void CopyNativeMotion("),
                "RESET": block(context, "    void ResetGuideHistory("),
                "FOLLOW": block(context, "    void FollowGuideSource(")}
    for name, body in sections.items():
        fixture = fixture.replace("// @" + name + "@", body)
    from f5_auto_ffx_fixture import render
    return render(fixture, context)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    cpp, binary = out/"f5-preparation.cpp", out/"f5-preparation"
    unit, allocator = source().split("// @ALLOCATION_HOOK@")
    cpp.write_text(unit)
    hook = out/"fail-allocation.cpp"
    hook.write_text(allocator)
    command = ["c++", "-std=c++20", "-O1", "-g", "-pthread", "-Wall", "-Wextra", "-Werror",
               "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
               "-I"+str(ROOT/"OptiScaler"), str(cpp), str(hook), "-o", str(binary)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out/"compile.log").write_text(compiled.stdout + compiled.stderr)
    if compiled.returncode:
        print(compiled.stderr)
    results = {}
    if not compiled.returncode:
        cases = CASES + (LIFETIME_CASES if preparation_source(ROOT) else [])
        # The official profile is persisted beside the runtime as dlssnr-amd.ini.
        profile = out/"dlssnr-amd.ini"
        profile.write_bytes(b"[RenoDX]\r\nNRFrameReuse=0\r\n")
        initial = profile.read_bytes(), profile.stat().st_mtime_ns
        for case in cases:
            try:
                run = subprocess.run([binary, case], cwd=out, capture_output=True, text=True, timeout=10,
                                     env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
                code, output = run.returncode, run.stdout + run.stderr
            except subprocess.TimeoutExpired:
                code, output = 124, "External test deadline expired"
            parsed = configparser.ConfigParser()
            parsed.read(profile)
            if ((profile.read_bytes(), profile.stat().st_mtime_ns) != initial
                    or parsed.getboolean("RenoDX", "NRFrameReuse")):
                code, output = 1, output+"Frame Reuse profile was modified"
            (out/(case+".log")).write_text(output)
            results[case] = code
            print(f"{case} exit={code} {output.strip()}", flush=True)
    passed = not compiled.returncode and len(results)==len(cases) and not any(results.values())
    (out/"results.json").write_text(json.dumps(dict(passed=passed, compile_command=command,
        compile_exit_code=compiled.returncode, cases=results, physical_gpu=False), indent=2)+"\n")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
