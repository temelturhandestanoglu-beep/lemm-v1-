#!/usr/bin/env python3
"""Exercise the complete D3D12 probe and both device creation hooks on CPU."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from test_custom_fg_runtime import block


IDENTIFY_HEADER = "OptiScaler/misc/IdentifyGpu.h"
IDENTIFY_SOURCE = "OptiScaler/misc/IdentifyGpu.cpp"
HOOKS_SOURCE = "OptiScaler/hooks/D3D12_Hooks.cpp"
STATE_HEADER = "OptiScaler/State.h"
TYPES_HEADER = "OptiScaler/OptiTypes.h"
VULKAN_SOURCE = "OptiScaler/hooks/Vulkan_Hooks.cpp"
SOURCES = (IDENTIFY_HEADER, IDENTIFY_SOURCE, HOOKS_SOURCE, STATE_HEADER, TYPES_HEADER, VULKAN_SOURCE)
CASES = (
    ("api-amd", "api"),
    ("api-intel", "api", "intel"),
    ("factory-amd", "factory"),
    ("factory-intel", "factory", "intel"),
    ("api-daniel", "api-host"),
    ("factory-daniel", "factory-host"),
    ("api-opengl", "opengl"),
    ("factory-foreign-early", "foreign"),
    ("probe-native-create", "api", "probe-create"),
    ("factory-native-failure", "factory", "failure"),
    ("nested-factory", "api", "nested"),
    ("api-null", "api", "null"),
    ("factory-null", "factory", "null"),
    ("api-daniel-null", "api-host", "null"),
    ("factory-daniel-null", "factory-host", "null"),
    ("api-opengl-null", "opengl", "null"),
    ("factory-foreign-null", "foreign", "null"),
    ("game-first-vulkan-classification", "factory", "failure", "game-first"),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def generate(sources):
    identify, probe, hooks, state, types, vulkan = (sources[name].decode() for name in SOURCES)
    extracts = {
        "TYPES": "\n".join(block(types, name) + ";" for name in (
            "enum class FSR4Support :", "namespace VendorId")) + "\n" +
        block(types, "inline bool IsFsr4Int8("),
        "IDENTIFY": re.sub(r"^#(?:include|pragma once).*$", "", identify, flags=re.M),
        "SCOPES": "\n".join(block(state, name) + ";" for name in (
            "class ScopedSkipSpoofingBase", "class ScopedSkipSpoofingGlobal",
            "class ScopedSkipSpoofingThread", "class ScopedSkipVulkanHooks", "class ScopedCreatingD3DDevice")),
        "PROBE": "\n\n".join(block(probe, name) for name in (
            "static std::optional<device_info::CardInfo> GetAmdCardInfo(",
            "std::vector<GpuInformation> IdentifyGpu::getAllGpus(",
            "GpuInformation IdentifyGpu::getPrimaryGpu(",
            "void IdentifyGpu::updateD3d12Capabilities(")),
        "HOOK_GLOBALS": "\n".join(re.search(r"^static [^;\n]*\b" + name + r" = [^;\n]+;",
                                            hooks, re.M)[0] for name in (
            "o_CreateDevice", "o_D3D12CreateDevice", "o_D3D12DeviceRelease",
            "_creatingD3D12Device", "_d3d12Captured", "_intelD3D12Device", "_intelD3D12DeviceRefTarget")),
        "HOOKS": "\n\n".join(block(hooks, name) for name in (
            "static HRESULT hkD3D12CreateDevice(", "static HRESULT hkCreateDevice(")),
        "VULKAN_CLASSIFICATION": block(vulkan, "static bool IsForeignCreate()"),
    }
    return extracts


def mark_probe_arrival(probe):
    # Publish arrival immediately before acquisition, and leave acquisition
    # and both production RAII scopes verbatim. Pre-B4 has no lock to mark.
    boundary = re.search(r"^([ \t]+)std::scoped_lock \w+\(probeDeviceMutex\);", probe, re.M)
    if boundary is None:
        boundary = re.search(r"^([ \t]+)ComPtr<ID3D12Device> localDevice;", probe, re.M)
    start = boundary.start()
    checkpoint = boundary[1] + "if (scenario->gameFirst) timeline.Signal(&Timeline::probeAtCreate);\n"
    return probe[:start] + checkpoint + probe[start:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ref", help="Read production sources from this pinned Git revision.")
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    sources = {
        name: subprocess.check_output(["git", "show", f"{args.ref}:{name}"], cwd=repo)
        if args.ref else (repo / name).read_bytes()
        for name in SOURCES
    }
    fixture_path = Path(__file__).with_name("d3d12_probe_serialization.cpp.in")
    fixture = fixture_path.read_bytes()
    contents, extracts = fixture.decode(), generate(sources)
    for marker, snippet in extracts.items():
        token = f"// @{marker}@"
        assert contents.count(token) == 1, token
        if marker == "PROBE":
            snippet = mark_probe_arrival(snippet)
        contents = contents.replace(token, snippet)
    unit = out / "d3d12_probe_serialization.cpp"
    unit.write_text(contents)
    binary = out / "d3d12_probe_serialization"
    compile_cmd = [
        "c++", "-std=c++20", "-g", "-O1", "-Wall", "-Wextra", "-Werror", "-pthread",
        "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
        "-fno-omit-frame-pointer", "-fno-pie", "-no-pie",
        "-I", str(repo / "OptiScaler/include"),
        "-I", str(repo / "external/magic_enum/include"),
        str(unit), "-o", str(binary),
    ]
    build = subprocess.run(compile_cmd, capture_output=True, text=True, timeout=90)
    (out / "compile.log").write_text(build.stdout + build.stderr)
    rows = []
    run_env = {"ASAN_OPTIONS": "detect_leaks=0", "DXIL_SPIRV_CONFIG": ""}
    if build.returncode:
        print(build.stderr, end="")
    else:
        for name, *flags in CASES:
            command = [str(binary), name, *flags]
            try:
                result = subprocess.run(command, capture_output=True, text=True, timeout=10,
                                        env={**os.environ, **run_env})
                output, code = result.stdout + result.stderr, result.returncode
            except subprocess.TimeoutExpired:
                output, code = f"FAIL {name} exceeded 10 seconds (possible deadlock)\n", 124
            (out / f"{name}.log").write_text(output)
            rows.append({"case": name, "command": command, "exit": code})
            print(output.strip(), flush=True)
    passed = sum(row["exit"] == 0 for row in rows)
    report = {
        "head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip(),
        "revision": args.ref or "working tree",
        "source_sha256": {name: sha(data) for name, data in sources.items()},
        "extracted_sha256": {name: sha(data.encode()) for name, data in extracts.items()},
        "fixture_sha256": {fixture_path.name: sha(fixture), Path(__file__).name: sha(Path(__file__).read_bytes())},
        "generated_sha256": sha(unit.read_bytes()),
        "compile_command": compile_cmd,
        "compile_exit": build.returncode,
        "run_env": run_env,
        "passed": passed,
        "failed": len(rows) - passed,
        "cases": rows,
        "windows_executed": False,
        "gpu_executed": False,
    }
    (out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    binary.unlink(missing_ok=True)
    print(f"B4 {report['revision']}: compile exit={build.returncode}, PASS={passed}, FAIL={report['failed']}")
    return int(passed != len(CASES))


if __name__ == "__main__":
    raise SystemExit(main())
