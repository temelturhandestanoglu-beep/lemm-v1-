#!/usr/bin/env python3
"""Exercise production depth capture, tracker hooks, sampling and conversion against API doubles."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

TESTS = Path(__file__).resolve().parent
BRIDGE = "OptiScaler/with_dx12/dx11_with_dx12_sc.cpp"
MENU = "OptiScaler/menu/menu_overlay_dx.cpp"
DEPTH = "OptiScaler/dlssnr/amd/Dx12SceneDepth.h"
CROSSING = "OptiScaler/with_dx12/dx11_depth_crossing.h"
FENCE = "OptiScaler/misc/GpuFence.h"
RETIRE = "OptiScaler/misc/GpuRetirement.h"
PRESENT = "OptiScaler/dlssnr/amd/PresentExperimental.h"
BOUNDARIES = "tests/depth_crossing_recovery.cpp.in"


def without_includes(source):
    return "\n".join(line for line in source.splitlines() if not line.startswith(("#include", "#pragma once")))


def between(source, start, stop):
    begin = source.index(start)
    return source[begin:source.index(stop, begin)]


def exact_shader(source):
    definition = between(source, "static constexpr char shader[] =", "D3D12_DESCRIPTOR_RANGE")
    return "".join(ast.literal_eval(part) for part in re.findall(r'"(?:[^"\\]|\\.)*"', definition))


def substitute_once(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f"Expected one boundary matching {before!r}")
    return source.replace(before, after)


def bridge_unit(files):
    boundary = files[BOUNDARIES].split("// @GPU@")[0]
    replacements = {
        "bool IsDx9BridgeHost(){return true;}": "bool IsDx9BridgeHost(){return hostProcess;}",
        "static int handles=": "static bool hostProcess=true; static int shaderViews=0; static int handles=",
        "bool fail=false,autoComplete=false,failWait=false;":
            "ID3D12Device* device=nullptr; HRESULT GetDevice(ID3D12Device** d){device->AddRef(); *d=device; return S_OK;} "
            "bool fail=false,autoComplete=false,failWait=false;",
        "{*v=new ID3D11ShaderResourceView;return S_OK;}": "{++shaderViews; *v=new ID3D11ShaderResourceView;return S_OK;}",
    }
    for old, new in replacements.items():
        boundary = substitute_once(boundary, old, new)
    unit = (TESTS / "depth_perf24_bridge.cpp.in").read_text()
    # HF2 wraps the following wait in HostProgress::Call. Keep the entire
    # capture block unchanged and stop at that statement's actual beginning.
    bridge = files[BRIDGE]
    capture_start = bridge.index("    ID3D12Resource* realDepth = nullptr;")
    wait_call = bridge.index("_WaitDx11ThenDx12()", capture_start)
    wait_start = bridge.rfind("\n    if (!", capture_start, wait_call) + 1
    assert capture_start < wait_start < wait_call
    inserts = {
        "BOUNDARIES": boundary,
        "GPU": without_includes(files[FENCE] + "\n" + files[RETIRE]),
        "OWNER": without_includes(files[CROSSING]),
        "IS_TARGET": next(line for line in files[PRESENT].splitlines() if line.startswith("inline bool IsTarget()")),
        "CAPTURE_BLOCK": bridge[capture_start:wait_start],
    }
    for key, value in inserts.items():
        unit = substitute_once(unit, "// @" + key + "@", value)
    return unit


def native_caller(menu):
    fn = menu[menu.index("void MenuOverlayDx::FinalImageFrameGen("):]
    qualification = between(fn, "    if (state.swapchainInteropApi", "    // This is a real native outer source entry")
    eligibility = between(fn, "    if (!AmdPresentExperimental::IsTarget() ||", "        auto settings =")
    tracking = between(fn, "        ID3D12Resource* sceneDepth =", "        AmdPresentExperimental::LayerInput")
    disabled = between(fn[fn.index("        ready = AmdPresentExperimental::Render("):],
                       "    else\n    {", "    if (!xefg)")
    return qualification + eligibility + tracking + "        output = sceneDepth;\n    }\n" + disabled


def native_unit(source, menu):
    """Historical v24 fixture, retained for C4 regression/negative-control replay."""
    # Retain declarations and all tracker methods except hardware setup/allocation and deferred COM destruction.
    tracker = without_includes(source).replace("class Tracker", "struct Tracker").replace("  private:", "  public:")
    start = tracker.index("    void Retire(")
    stop = tracker.index("\n    }\n", tracker.index("    ComPtr<ID3D12Resource> Buffer(", start)) + len("\n    }")
    capacity = between(source, "        hd.NumDescriptors =", "        hd.Flags =")
    tracker = tracker[:start] + """
    void Retire(ID3D12CommandQueue*, std::vector<IUnknown*>&) {}
    void Setup(ID3D12CommandQueue*) {
        ++counts.setups;
        struct { UINT NumDescriptors{}; } hd;
        """ + capacity + """
        descriptors.resize(hd.NumDescriptors);
    }
    ComPtr<ID3D12Resource> Buffer(UINT64, D3D12_HEAP_TYPE, bool) { return new ID3D12Resource; }
""" + tracker[stop:]
    # Execute the shader arithmetic for one sample per recorded dispatch. Only the HLSL interface syntax is adapted.
    shader = exact_shader(source)
    shader = re.sub(r":register\([tub]\d+\)", "", shader)
    shader = re.sub(r"cbuffer \w+\{(.*?)\};", r"\1", shader)
    shader = shader.replace("[numthreads(8,8,1)]", "").replace(":SV_DispatchThreadID", "")
    unit = (TESTS / "depth_perf24_native.cpp.in").read_text()
    unit = substitute_once(unit, "// @NATIVE_CALLER@", native_caller(menu))
    operation = re.search(r"uint width,height,pitch,mode,invert,(\w+);", shader)[1]
    unit = substitute_once(unit, "// @SHADER_OPERATION@", "Shader::" + operation)
    return substitute_once(substitute_once(unit, "// @SHADER@", shader), "// @TRACKER@", tracker)


CASES = {
    "bridge": ["off-existing-fg-host", "off-existing-fg-native11", "off-no-fg", "fg-cold", "nr-only",
               "fsr-only", "size-mismatch", "not-target", "native-depth-disabled", "native-off-on", "other-fg-input"],
    "native": ["continuous", "off-on", "null-queue", "new-queue", "new-size", "sticky-failure", "still-disabled",
               "stale-list", "dirty-frame-rearm", "paused-barrier", "late-sample", "drop-sample", "replace-buffer", "reuse-buffer", "threshold", "ambiguous",
               "warm-standard", "warm-reversed", "slot-busy", "after-discovery", "descriptor-rearm", "late-slot-notification",
               "caller-off", "caller-null", "caller-target", "caller-feature", "caller-runtime", "caller-no-provider",
               "caller-foreign", "caller-interop", "caller-no-owner", "caller-alias"],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=TESTS.parent)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    paths = [BRIDGE, DEPTH, CROSSING, FENCE, RETIRE, PRESENT, MENU, BOUNDARIES]
    files = {name: (args.repo / name).read_text() for name in paths}
    record = {"source_sha256": {name: hashlib.sha256((args.repo / name).read_bytes()).hexdigest() for name in paths},
              "builds": {}, "cases": []}
    cases = dict(CASES)
    if "    void Retire(" in files[DEPTH]:
        native = native_unit(files[DEPTH], files[MENU])
        record["native_contract"] = "historical v24 ring; historical source only"
    else:
        from test_depth_perf25 import native_unit as current_native_unit, CASES as CURRENT_NATIVE_CASES
        native, manifest = current_native_unit(args.repo.resolve())
        cases["native"] = CURRENT_NATIVE_CASES
        record["native_contract"] = manifest
    for name, unit in (("bridge", bridge_unit(files)), ("native", native)):
        cpp = args.out / (name + ".cpp")
        binary = args.out / name
        cpp.write_text(unit)
        cmd = [os.environ.get("CXX", "g++"), "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
               "-include", str(TESTS.parent / "OptiScaler/diagnostics/HostProgress.h"),
               "-Wno-unused-parameter", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
               "-fno-omit-frame-pointer", "-no-pie", str(cpp), "-o", str(binary)]
        build = subprocess.run(cmd, capture_output=True, text=True)
        record["builds"][name] = {"command": cmd, "exit": build.returncode}
        (args.out / (name + "-build.log")).write_text(build.stdout + build.stderr)
        if build.returncode:
            print(build.stderr)
            continue
        for case in cases[name]:
            run = subprocess.run([str(binary.resolve()), case], capture_output=True, text=True,
                                 env=dict(os.environ, ASAN_OPTIONS="detect_leaks=0", LSAN_OPTIONS="detect_leaks=0"))
            print(name, case, run.returncode, run.stdout.strip(), run.stderr.strip())
            record["cases"].append({"suite": name, "case": case, "exit": run.returncode,
                                    "stdout": run.stdout.strip(), "stderr": run.stderr.strip()})
    record["passed"] = len(record["cases"]) == sum(map(len, cases.values())) and not any(build["exit"] for build in record["builds"].values()) and all(
        case["exit"] == 0 for case in record["cases"])
    (args.out / "results.json").write_text(json.dumps(record, indent=2) + "\n")
    return int(not record["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
