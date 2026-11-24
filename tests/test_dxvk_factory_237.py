#!/usr/bin/env python3
"""Exercise real loader branches, Vulkan create, and internal factory calls at CPU driver boundaries."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from test_custom_fg_runtime import block


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    product = args.repo / "OptiScaler"
    loader = (product / "hooks/LibraryLoad_Hooks.cpp").read_text()
    state = (product / "State.h").read_text()
    vulkan = (product / "hooks/Vulkan_Hooks.cpp").read_text()
    identify = (product / "misc/IdentifyGpu.cpp").read_text()
    interop = (product / "with_dx12/with_dx12.cpp").read_text()
    names = (product / "DllNames.h").read_text()
    kernel = (product / "hooks/Kernel_Hooks.cpp").read_text()
    wrappers = ("K32_LoadLibraryW", "K32_LoadLibraryA", "K32_LoadLibraryExW", "K32_LoadLibraryExA", "KB_LoadLibraryExW")
    sections = {
        "KERNEL": block(kernel, "static inline HMODULE CheckLoad(") + "\n" +
                  "\n".join(block(kernel, "HMODULE KernelHooks::hk_" + name + "(") for name in wrappers),
        "PATH": loader.split("// #define LOG_LIB_OPERATIONS")[1].split("HMODULE LibraryLoadHooks::LoadLibraryCheckA")[0],
        "NAMES": block(names, "inline static bool CompareFileNameW(") + "\n" + block(names, "inline static bool CheckDllNameW("),
        "D3D_SCOPE": block(state, "class ScopedCreatingD3DDevice") + ";",
        "ALIAS": block(loader, "    if ((State::Instance().workingMode"),
        "OVERLAY": block(loader, "else if (CheckDllNameW(&libName, &overlayNamesW))").removeprefix("else "),
        "VK": block(vulkan, "static bool IsForeignCreate()") + "\n" + block(vulkan, "static VkResult hkvkCreateInstance("),
        "IDENTIFY": identify.split("ComPtr<IDXGIFactory4> factory;", 1)[1].split("ComPtr<IDXGIAdapter> adapter;")[0],
        "INTEROP": interop.split("IDXGIFactory2* factory = nullptr;", 1)[1].split("if (FAILED(result) || factory == nullptr)")[0],
    }
    # The pre-fix revision has no Vulkan marker. Its inert observation slot lets the same fixture run RED.
    markers = re.findall(r"^\s*(inline static (?:thread_local )?bool creating(?:D3DDevice|VulkanInstance) = false;)",
                         state, re.MULTILINE)
    if not any("creatingVulkanInstance" in marker for marker in markers):
        markers.append("inline static bool creatingVulkanInstance = false;")
    sections["MARKERS"] = "\n".join(markers)
    fixture = Path(__file__).with_name("dxvk_factory_237.cpp.in").read_text()
    for name, section in sections.items():
        fixture = fixture.replace("// @" + name + "@", section)
    unit = out / "test.cpp"
    unit.write_text(fixture)
    binary = out / "dxvk_factory"
    subprocess.run(["c++", "-std=c++20", "-g", "-O1", "-fsanitize=undefined", "-fno-sanitize-recover=all",
                    "-pthread", str(unit), "-o", str(binary)], check=True)
    cases = ["system-chain", "system-original", "bare-name", "local-copy", "serve-original", "nested-overlay",
             "overlay-while-d3d", "overlay-while-vk", "failed-probe-retry", "vk-success", "vk-failed-nested",
             "own-instance", "foreign-pass-through", "identify-factory", "interop-factory", "interop-system-factory",
             "k32-w", "k32-a", "k32-exw-data", "k32-exa-resource", "kb-exw-file", "k32-exw-search"]
    results = {}
    for case in cases:
        result = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=5)
        results[case] = result.returncode
        print(case, result.returncode, result.stderr.strip())
    (out / "results.json").write_text(json.dumps({"exit_codes": results, "gpu_executed": False}, indent=2) + "\n")
    return int(any(results.values()))


if __name__ == "__main__":
    raise SystemExit(main())
