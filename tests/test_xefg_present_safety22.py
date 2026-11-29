#!/usr/bin/env python3
"""Run actual XeFG admission, state transitions, identity and native-hook branches with injected SDK results."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from test_xefg_nonblocking_admission_s12 import FIXTURE, function

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
root, out = args.repo.resolve(), args.out.resolve()
out.mkdir(parents=True, exist_ok=True)
provider = (root / "OptiScaler/framegen/xefg/XeFG_Dx12.cpp").read_text()
hook = (root / "OptiScaler/hooks/FG_Hooks.cpp").read_text()
mutex = (root / "OptiScaler/OwnedMutex.h").read_text()
start = hook.index("HRESULT FGHooks::FGPresent(")
prefix = hook[start:hook.index("    LmvEvidence::PresentMutexLease<IFGFeature> guideLock, frameLock;", start)]
start = hook.index("        const bool prepared = bridgeDlssg", start)
prepare = hook[start:hook.index("\n    }\n    else if (willPresent", start)]
start = hook.index("    const auto* hostGuideOwner = ", start)
forward = hook[start:hook.index("\n\n    if (finalImage)", start)]
sdk_header=(root/"OptiScaler/framegen/xefg/XeFG_Dx12.h").read_text()
static_start=provider.index("        else if (_dynamicActive)")
static_end=provider.index("_dynamicActive = dynamic;",static_start)+len("_dynamicActive = dynamic;")
fragments = {
    "static_dispatch": provider[static_start:static_end],
    "key": function(sdk_header,"    xefg::NativePresentKey NativeKey("),
    "nested": function(hook,"template<class Forward>\nstatic HRESULT ForwardNestedPresent("),
    "entries": function(hook,"HRESULT FGHooks::hkFGPresent(")+"\n"+function(hook,"HRESULT FGHooks::hkFGPresent1("),
    "mutex": mutex[mutex.index("class OwnedMutex"):],
    "set": function(provider, "xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled("),
    "safe": function(provider, "bool XeFG_Dx12::PresentSafe("),
    "identity": function(provider, "std::uintptr_t XeFG_Dx12::PresentOwnerIdentity("),
    "qualify": function(provider, "XeFG_Dx12::PresentSource XeFG_Dx12::QualifyPresentSource("),
    "suppress": function(provider, "bool XeFG_Dx12::SuppressAdmission("),
    "skip": function(provider, "void XeFG_Dx12::SkipPresentAdmission("),
    "rearm": function(provider, "bool XeFG_Dx12::RearmAdmission("),
    "dynamic": function(provider, "void XeFG_Dx12::SetGenerationOff("),
    "hook_prefix": prefix,
    "prepare": prepare,
    "paused": function(hook,"        if (xefgOwner == fg && !xefgOwner->PresentSafe(false))"),
    "observe": next(line for line in hook.splitlines() if "::Scope xefgObservation(" in line),
    "native": forward,
}
source = FIXTURE.split("void Check(bool ok", 1)[0]
source = source.replace("struct IFGFeature {","std::function<void()> duringPreparation;\nstruct IFGFeature {").replace("return prepared;","if(duringPreparation)duringPreparation();return prepared;")
source = source.replace("struct XeFG_Dx12:IFGFeature {","""struct XeFG_Dx12:IFGFeature {
    uint64_t _sdkContextGeneration=1;
    bool _dynamicActive=true, _dynamicCapActive=false;
    struct Controller{unsigned resets=0;void Reset(){++resets;}}_dynamicCount,_dynamicCap;
    void StaticDispatch(bool dynamic=false);
""").replace("    bool PresentSafe(bool) const;", "// @key@\n    bool PresentSafe(bool) const;")
source = source.replace("struct State {","struct State { double xefgDynamicCapFps=0;")
source = source.replace("struct FGHooks {","struct FGHooks {static HRESULT hkFGPresent(IDXGISwapChain*,UINT,UINT);static HRESULT hkFGPresent1(IDXGISwapChain1*,UINT,UINT,const DXGI_PRESENT_PARAMETERS*);")
source = source.replace("// @hook@", (root / "tests/xefg_present_safety22.inc").read_text())
for label, body in fragments.items():
    source = source.replace(f"// @{label}@", body)
unit, binary = out / "present-safety.cpp", out / "present-safety"
unit.write_text(source)
subprocess.run(["c++", "-std=c++20", "-I", str(root), "-O1", "-g", "-pthread", "-DDONT_USE_XMX", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-pie", "-no-pie", str(unit), "-o", str(binary)], check=True)
result = subprocess.run([str(binary)], capture_output=True, text=True, env={**os.environ, "ASAN_OPTIONS":"detect_leaks=0"})
print(result.stdout + result.stderr, end="")
(out / "results.json").write_text(json.dumps(dict(exit_code=result.returncode, output=result.stdout+result.stderr,
    production_bodies_sha256={k: hashlib.sha256(v.encode()).hexdigest() for k,v in fragments.items()},
    native_windows=False, physical_gpu=False), indent=2))
raise SystemExit(result.returncode)
