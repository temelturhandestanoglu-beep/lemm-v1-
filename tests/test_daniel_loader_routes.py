#!/usr/bin/env python3
"""Execute both complete production GetProcAddress hooks at fake Win32 boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def function(src, name):
    start = src.index('FARPROC WINAPI KernelHooks::' + name + '(')
    end = src.index('{', start) + 1
    depth = 1
    while depth:
        depth += (src[end] == '{') - (src[end] == '}')
        end += 1
    return src[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = (root / 'OptiScaler/hooks/Kernel_Hooks.cpp').read_text()
    production = '\n\n'.join(function(source, name) for name in
                            ('hk_K32_GetProcAddress', 'hk_KB_GetProcAddress'))
    policy = (root / 'OptiScaler/framegen/nvngx/DanielNgxRouting.h').read_text()
    fixture = r'''
#include <cstring>
#include <iostream>
#include <string>
#include <string_view>
#define WINAPI
#define LOG_TRACE(...)
using HMODULE = void*;
using LPCSTR = const char*;
using FARPROC = void(*)();
int hostToken, optiToken, otherToken, markToken, amdToken;
int hostCallerToken, gameCallerToken, forwardingCallerToken;
HMODULE host = &hostToken, dllModule = &optiToken, other = &otherToken;
HMODULE amdxc64Mark = &markToken, amd = &amdToken;
void* caller = &gameCallerToken;
HMODULE runtimeModule = host, seenModule = nullptr;
LPCSTR seenName = nullptr;
int originalK32Calls = 0, originalKBCalls = 0, rawCalls = 0, nestedKBCalls = 0;
int lookups = 0, callerChecks = 0;
bool missingOptiExport = false;
void hostExport() {} void optiExport() {} void otherExport() {} void amdExport() {}
void* _ReturnAddress() { return caller; }
namespace DanielRuntime {
HMODULE Module() { return runtimeModule; }
bool IsHostCaller(void* address) { ++callerChecks; return address == &hostCallerToken; }
}
#include "framegen/nvngx/DanielNgxRouting.h"
enum class FSR4Support { None, Supported };
namespace IdentifyGpu {
struct Gpu { FSR4Support fsr4Support = FSR4Support::None; } gpu;
Gpu getPrimaryGpu() { return gpu; }
}
namespace Util { HMODULE GetCallerModule(void*) { return other; } }
int lstrcmpA(const char* a, const char* b) { return std::strcmp(a, b); }
namespace Amdxc64Hooks { void hkAmdExtD3DCreateInterface() {} }
namespace KernelHooks {
FARPROC hk_K32_GetProcAddress(HMODULE, LPCSTR);
FARPROC hk_KB_GetProcAddress(HMODULE, LPCSTR);
}
FARPROC lookup(HMODULE module, LPCSTR name) {
    // Preserve the pointer as passed: null/ordinal names must never be dereferenced.
    ++lookups; seenModule = module; seenName = name;
    if (module == dllModule) return missingOptiExport ? nullptr : &optiExport;
    if (module == host) return &hostExport;
    if (module == amd) return &amdExport;
    return &otherExport;
}
FARPROC rawGetProcAddress(HMODULE module, LPCSTR name) {
    ++rawCalls; return lookup(module, name);
}
FARPROC o_KB_GetProcAddress(HMODULE module, LPCSTR name) {
    ++originalKBCalls; return lookup(module, name);
}
FARPROC o_K32_GetProcAddress(HMODULE module, LPCSTR name) {
    ++originalK32Calls; ++nestedKBCalls;
    void* saved = caller;
    // Real K32 forwarding hides the original host return address from the KB hook.
    caller = &forwardingCallerToken;
    FARPROC result = KernelHooks::hk_KB_GetProcAddress(module, name);
    caller = saved;
    return result;
}
namespace KernelBaseProxy {
auto GetProcAddress_() { return &rawGetProcAddress; }
HMODULE getModule(const wchar_t*) { return amd; }
auto GetModuleHandleW_() { return &getModule; }
}
// @PRODUCTION@
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    std::string mode = argv[1];
    bool k32 = mode.starts_with("k32-");
    std::string kind = mode.substr(mode.find('-') + 1);
    LPCSTR name = "NVSDK_NGX_D3D12_CreateFeature";
    HMODULE input = host, expectedModule = host;
    FARPROC expectedResult = &hostExport;
    bool direct = false, fsrIntercept = false;
    if (kind == "game-sr" || kind == "game-nr" || kind == "missing-opti") {
        expectedModule = dllModule; expectedResult = &optiExport; direct = k32;
        if (kind == "game-nr") name = "NVSDK_NGX_D3D12_EvaluateFeature";
        if (kind == "missing-opti") { missingOptiExport = true; expectedResult = nullptr; }
    } else if (kind == "host-sr") {
        caller = &hostCallerToken; direct = k32;
    } else if (kind == "unrelated") {
        input = expectedModule = other; expectedResult = &otherExport;
    } else if (kind == "nonngx") {
        name = "GetHostVersion"; direct = k32;
    } else if (kind == "null") {
        name = nullptr;
    } else if (kind == "ordinal") {
        name = reinterpret_cast<LPCSTR>(17);
    } else if (kind == "inactive") {
        runtimeModule = nullptr;
    } else if (kind == "fsr4-enabled" || kind == "fsr4-inactive") {
        input = amdxc64Mark; name = "AmdExtD3DCreateInterface";
        if (kind == "fsr4-enabled") {
            IdentifyGpu::gpu.fsr4Support = FSR4Support::Supported;
            fsrIntercept = true; expectedResult = &Amdxc64Hooks::hkAmdExtD3DCreateInterface;
        } else {
            expectedModule = amd; expectedResult = &amdExport;
        }
    } else { std::cerr << "unknown case\n"; return 2; }
    FARPROC actual = k32 ? KernelHooks::hk_K32_GetProcAddress(input, name)
                         : KernelHooks::hk_KB_GetProcAddress(input, name);
    int expectedOriginal32 = k32 && !direct && !fsrIntercept;
    int expectedOriginalKB = !fsrIntercept && !direct;
    int expectedLookups = !fsrIntercept;
    bool noCallerCheck = kind == "null" || kind == "ordinal" || kind == "inactive" ||
                         kind == "unrelated" || kind.starts_with("fsr4-");
    if (actual != expectedResult || lookups != expectedLookups ||
        originalK32Calls != expectedOriginal32 || originalKBCalls != expectedOriginalKB ||
        rawCalls != int(direct) || nestedKBCalls != expectedOriginal32 ||
        (!fsrIntercept && (seenModule != expectedModule || seenName != name)) ||
        (noCallerCheck && callerChecks != 0) || (!noCallerCheck && callerChecks != 1)) {
        std::cerr << "route mismatch: " << mode << " lookups=" << lookups
                  << " originalK32=" << originalK32Calls << " originalKB=" << originalKBCalls
                  << " raw=" << rawCalls << " nestedKB=" << nestedKBCalls
                  << " callerChecks=" << callerChecks << "\n";
        return 1;
    }
    std::cout << "PASS " << mode << " lookups=" << lookups << " raw=" << rawCalls
              << " nestedKB=" << nestedKBCalls << "\n";
}
'''
    unit = out / 'loader.cpp'
    unit.write_text(fixture.replace('// @PRODUCTION@', production))
    command = ['c++', '-std=c++20', '-O1', '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
               '-I', str(root / 'OptiScaler'), str(unit), '-o', str(out / 'loader')]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr)
    rows = []
    if compiled.returncode:
        print(compiled.stderr)
    else:
        cases = [prefix + '-' + kind for prefix in ('k32', 'kb') for kind in
                 ('game-sr', 'game-nr', 'host-sr', 'unrelated', 'nonngx', 'null', 'ordinal',
                  'inactive', 'missing-opti')]
        cases += ['k32-fsr4-enabled', 'k32-fsr4-inactive']
        for case in cases:
            run = subprocess.run([str(out / 'loader'), case], capture_output=True, text=True,
                                 env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0',
                                      'UBSAN_OPTIONS': 'halt_on_error=1'}, timeout=10)
            rows.append(dict(case=case, exit_code=run.returncode, output=run.stdout + run.stderr))
            print(rows[-1])
    (out / 'results.json').write_text(json.dumps(dict(
        compile_exit_code=compiled.returncode, cases=rows,
        production_sha256=hashlib.sha256((production + '\n' + policy).encode()).hexdigest(),
        hooks_sha256=hashlib.sha256(production.encode()).hexdigest(),
        routing_policy_sha256=hashlib.sha256(policy.encode()).hexdigest(),
        windows_executed=False, gpu_executed=False), indent=2))
    return int(compiled.returncode != 0 or any(row['exit_code'] for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
