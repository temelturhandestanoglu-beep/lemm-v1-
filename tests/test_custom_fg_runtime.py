#!/usr/bin/env python3
"""Run the actual custom NGX loader, FG wrapper, proxy, and parameter-table code on a CPU.

The DLL/OS/GPU boundaries are fakes. Production classes, dispatch functions,
readiness checks, capability getter and NVNGX parameter storage are verbatim.
Each case is isolated so a missing indirect-call guard is reported as a crash.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def block(source, signature):
    start = source.index(signature)
    end = source.index("{", start) + 1
    depth = 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    read = lambda name: (root / name).read_text()
    strip_includes = lambda text: re.sub(r"^\s*#(?:include|pragma once).*$", "", text, flags=re.M)

    proxy_types = read("OptiScaler/proxies/NVNGX_Proxy.h")
    typedefs = re.findall(r"typedef NVSDK_NGX_Result \(\*(PFN_(?:D3D12|VULKAN)_\w+)\)[\s\S]*?;", proxy_types)
    needed = set(re.findall(r"\bPFN_(?:D3D12|VULKAN)_\w+", read("OptiScaler/framegen/nvngx/Nvngx_DllProxy.h")))
    declarations = "\n".join(re.search(r"typedef NVSDK_NGX_Result \(\*" + name + r"\)[\s\S]*?;", proxy_types)[0]
                             for name in typedefs if name in needed)
    parameters_h = read("OptiScaler/NVNGX_Parameter.h")
    parameters_h = parameters_h[:parameters_h.index("/**\n * @brief Allocates")]
    parameters_cpp = read("OptiScaler/NVNGX_Parameter.cpp")
    parameters_cpp = (parameters_cpp[parameters_cpp.index("NVNGX_Parameters::NVNGX_Parameters("):
                                     parameters_cpp.index("std::vector<std::string> NVNGX_Parameters::enumerate()")]
                      + block(parameters_cpp, "template <typename T> void NVNGX_Parameters::setT(")
                      + "\n" + block(parameters_cpp, "template <typename T> NVSDK_NGX_Result NVNGX_Parameters::getT("))

    production = (strip_includes(parameters_h) + parameters_cpp
                  + strip_includes(read("OptiScaler/framegen/nvngx/IFGNvngx.h")) + declarations
                  + strip_includes(read("OptiScaler/framegen/nvngx/Nvngx_DllProxy.h"))
                  + strip_includes(read("OptiScaler/framegen/nvngx/Nvngx_Custom.h"))
                  + strip_includes(read("OptiScaler/framegen/nvngx/Nvngx_DllProxy.cpp"))
                  + block(read("OptiScaler/framegen/nvngx/Nvngx_Custom.cpp"), "void Nvngx_Custom::LoadLibraries()"))
    wrapper_types = strip_includes(read("OptiScaler/framegen/nvngx/Nvngx_FG.h"))
    fake_providers = """
class Nvngx_FFX : public Nvngx_Custom { public: Nvngx_FFX():Nvngx_Custom("FFX") {} };
class Nvngx_Arturs : public Nvngx_Custom { public: Nvngx_Arturs():Nvngx_Custom("Arturs") {} };
class Nvngx_Combo : public Nvngx_Custom { public: Nvngx_Combo():Nvngx_Custom("Combo") {} };
class Nvngx_Nukems : public Nvngx_Custom { public: Nvngx_Nukems():Nvngx_Custom("Nukems") {} void setDebugView(bool) {} void setInterpolatedOnly(bool) {} };
// 1.1.8: OpenNR's OpenFG provider (its own runtime; not exercised by these custom-runtime cases)
class Nvngx_OpenFG : public Nvngx_Custom { public: Nvngx_OpenFG():Nvngx_Custom("OpenFG") {} };
NVSDK_NGX_Result TestDanielSettings(NVSDK_NGX_Handle*, NVSDK_NGX_Parameter*);
class Nvngx_Daniel : public Nvngx_Custom { public: Nvngx_Daniel():Nvngx_Custom("Daniel") {} FGNvngxReplacement getType() override { return FGNvngxReplacement::Daniel; } NVSDK_NGX_Result D3D12_GetCurrentSettings(NVSDK_NGX_Handle* h,NVSDK_NGX_Parameter* p) override { return TestDanielSettings(h,p); } NVSDK_NGX_Result D3D12_ValidateShutdown(ID3D12Device*, const void** identity){if(identity)*identity=this;return 1;} };
"""
    wrapper = wrapper_types + fake_providers + strip_includes(read("OptiScaler/framegen/nvngx/Nvngx_FG.cpp"))
    fixture = Path(__file__).with_name("custom_fg_runtime.cpp.in").read_text()
    export_entries = []
    for name in typedefs:
        if name not in needed:
            continue
        api = "DX12" if name.startswith("PFN_D3D12") else "Vulkan"
        suffix = name.removeprefix("PFN_")
        export_entries.append('if (n == "NVSDK_NGX_' + suffix + '") return reinterpret_cast<void*>(&Export<'
                              + name + ', API::' + api + ', Op::' + suffix + '>::Call);')
    operations = ",".join(name.removeprefix("PFN_") for name in typedefs if name in needed)
    unit = out / "custom_fg_runtime.cpp"
    unit.write_text(fixture.replace("// @OPERATIONS@", "enum class Op { None," + operations + "};")
                   .replace("// @PRODUCTION@", production)
                   .replace("// @WRAPPER@", wrapper)
                   .replace("// @EXPORTS@", "\n".join(export_entries)))
    binary = out / "custom_fg_runtime"
    command = ["c++", "-std=c++20", "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
               "-pthread", "-I" + str(root / "external/unordered_dense/include"), str(unit), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(result.stdout + result.stderr)
    if result.returncode:
        print(result.stderr)
        return result.returncode
    cases = ["capacity-five", "capacity-three", "capacity-missing", "capacity-zero", "capacity-negative",
             "capacity-populate-fails", "capacity-no-export", "vulkan-only", "active-vulkan", "unloaded",
             "after-init", "failed-init", "api-specific-init", "no-reset-recursion", "forwarding",
             "dx-init-ext-only", "dx-init-only", "vk-init-ext2-only", "vk-init-only",
             "shutdown1-fallback", "shutdown-needs-device", "vk-create1-fallback", "vk-create-needs-device",
             "capacity-unsigned", "retry-missing", "retry-populate-fails", "vk-failed-init",
             "dx-selected-vulkan-only", "vk-selected-dx-only", "vk-ext-only", "existing-provider-init", "init-argument-forwarding"]
    for api in ["D3D12", "VULKAN"]:
        cases += ["partial-" + api + "-" + op for op in
                  ["Init", "Shutdown", "GetScratchBufferSize", "CreateFeature", "ReleaseFeature", "EvaluateFeature"]]
        cases += ["optional-" + api + "-GetFeatureRequirements", "optional-" + api + "-PopulateParameters_Impl"]
    for api in ["dx12", "vulkan", "vulkan-create1"]:
        cases += ["wrapper-" + api + "-" + scenario for scenario in
                  ["create-failure", "null-create", "release-failure", "repeat", "reset-resize", "stale", "concurrent", "double-release", "native-fsr", "native-dlss", "opti", "init-failure"]]
    cases += ["wrapper-availability-" + variant for variant in ["both", "dx-only", "vk-only", "partial", "unloaded"]]
    cases += ["daniel-no-fallback", "daniel-stale-provider", "daniel-current-settings", "daniel-settings-stale", "daniel-settings-concurrent"]
    records = []
    for case in cases:
        # LeakSanitizer is unavailable under the host ptrace runner; native feature ownership is counted
        # explicitly by the fake DLL boundary. AddressSanitizer and UBSan still check wrapper lifetime.
        result = subprocess.run([str(binary), case], capture_output=True, text=True,
                                env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
        (out / (case + ".log")).write_text(result.stdout + result.stderr)
        print(case, "exit=" + str(result.returncode), result.stdout.strip(), result.stderr.strip(), flush=True)
        records.append({"case": case, "exit_code": result.returncode, "stdout": result.stdout, "stderr": result.stderr})
    (out / "results.json").write_text(json.dumps({"compile_command": command,
        "production_sha256": hashlib.sha256((production + wrapper).encode()).hexdigest(), "cases": records,
        "windows_executed": False, "gpu_executed": False,
        "boundaries": "Fake loader/export lookup and native graphics types; real production loader/proxy/parameter/FG wrapper code"}, indent=2) + "\n")
    return int(any(record["exit_code"] for record in records))


if __name__ == "__main__":
    raise SystemExit(main())
