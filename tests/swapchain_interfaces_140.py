"""Compile the three wrapper lifecycles and native forwarding against COM doubles."""
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from swapchain_lifetime_140 import ROOT, function, safe_release_macro


MAIN = "wrapped/wrapped_swapchain"
FACTORY = "wrapped/wrapped_factory"
REPROJECTION = "framegen/reprojection/swapchain/reprojectionSwapchain"


def wrapper(path, name, convention, methods, extra=()):
    source = f"OptiScaler/{path}.cpp"
    bodies = [function(source, signature) for signature in (
        f"{name}::{name}(",
        f"{name}::~{name}(",
        f"HRESULT {convention} {name}::QueryInterface(",
        f"ULONG {convention} {name}::AddRef(",
        f"ULONG {convention} {name}::Release(",
        *(f"{result} {convention} {name}::{method}(" for result, method in methods),
        *extra,
    )]
    header = (ROOT / f"OptiScaler/{path}.h").read_text()
    declarations = []
    for body in bodies:
        signature = body.split("{", 1)[0].split("\n    : ", 1)[0].strip()
        if "::WaitForGPUIdle(" in signature:
            default = re.search(r"WaitForGPUIdle\(DWORD milliseconds\s*=\s*([^)]*)\)", header).group(1)
            signature = signature.replace("DWORD milliseconds", f"DWORD milliseconds = {default}")
        declarations.append(signature.replace(f"{name}::", "", 1) + ";")
    aliases = re.findall(r"^(    IDXGI\w+\* _real\d? = nullptr;)(?: //[^\n]*)?$", header, re.MULTILINE)
    # Keep the wrapper's actual owner storage declaration with its constructor.
    aliases += [line for line in header.splitlines() if re.match(r"    (?:std::uintptr_t|bool) _lifecycle", line)]
    return "\n".join(aliases + declarations), "\n\n".join(bodies)


def local_present(path):
    source = f"OptiScaler/{path}.cpp"
    body = function(source, "static HRESULT LocalPresent(")
    signature, _ = body.split("{", 1)
    # Main's normal native call now returns from its safety-wrapped lambda.
    # Scope extraction to that lambda, never the earlier shutdown shortcut.
    native = function(source, "const auto forwardNative = [&]() -> HRESULT") if path == MAIN else body
    matches = list(re.finditer(
        r"[ \t]+if \(pPresentParameters == nullptr\)\n"
        r"[ \t]+(?P<operation>return|presentResult\s*=)[ \t]+pSwapChain->Present\([^\n]+\);\n"
        r"[ \t]+else\n[ \t]+(?P=operation)[ \t]+[^\n]+->Present1\([^\n]+\);", native
    ))
    if len(matches) != 1:
        raise ValueError(f"{source}: expected one native Present/Present1 forwarding branch, found {len(matches)}")
    forwarding = matches[0].group()
    owner = "    assert(nativeOwner == expectedOwner);\n" if path == MAIN else ""
    declaration = "    HRESULT presentResult;\n" if matches[0]["operation"].startswith("presentResult") else ""
    result = "\n    return presentResult;" if declaration else ""
    return signature + "{\n" + declaration + owner + forwarding + result + "\n}"


def run():
    present = [("HRESULT", "Present"), ("HRESULT", "Present1")]
    wrappers = {
        "main": wrapper(MAIN, "WrappedIDXGISwapChain4", "STDMETHODCALLTYPE", present, [
            "HRESULT WrappedIDXGISwapChain4::PresentImpl(",
            "HRESULT WrappedIDXGISwapChain4::Present1Impl(",
            "HRESULT WrappedIDXGISwapChain4::WaitForGPUIdle(",
        ]),
        "factory": wrapper(FACTORY, "WrappedIDXGIFactory7", "__stdcall", [
            ("HRESULT", "RegisterAdaptersChangedEvent"),
        ]),
        "reprojection": wrapper(REPROJECTION, "ReprojectionDXGISwapChain", "STDMETHODCALLTYPE", present),
    }
    with TemporaryDirectory() as td:
        tmp = Path(td)
        for name, (declarations, definitions) in wrappers.items():
            (tmp / f"{name}_declarations.inc").write_text(declarations)
            (tmp / f"{name}_definitions.inc").write_text(definitions)
        (tmp / "present.inc").write_text(local_present(MAIN) + "\n" + local_present(REPROJECTION))
        lifecycle="OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h"
        # Real OwnerRegistry and real TLS admission scopes; only canonical COM
        # identity discovery is supplied by this fixture's Native ledger.
        scopes='\n'.join(function(lifecycle, marker)+(';' if marker.startswith('class ') else '')
                         for marker in ['namespace OwnerScopes','class NativeForwardScope','class PresentScope'])
        (tmp/'native_owner_scope103.inc').write_text(
            '#include "'+str(ROOT/'OptiScaler/framegen/lifecycle/FrameBundle.h')+'"\n'+r'''
namespace FrameLifecycle::Dx12 {
inline std::uintptr_t Identity(Native* source){return source?reinterpret_cast<std::uintptr_t>(source->ledger.base):0;}
inline bool RegisterOwner(Native* source,std::uintptr_t owner,std::uint32_t provider){
    const auto canonical=Identity(source);
    return Owners().Claim(canonical,owner,provider).has_value() &&
        Owners().AddAlias(reinterpret_cast<std::uintptr_t>(source),canonical);
}
inline std::optional<OwnerSnapshot> OwnerOf(IUnknown* source){
    return Owners().Snapshot(reinterpret_cast<std::uintptr_t>(source));
}
'''+scopes+'\n}\n')
        for name in ("QueueIdle.h", "GpuFence.h", "GpuRetirement.h", "StageTiming103.h"):
            (tmp / name).write_bytes((ROOT / "OptiScaler/misc" / name).read_bytes())
        (tmp / "OwnedMutex.h").write_bytes((ROOT / "OptiScaler/OwnedMutex.h").read_bytes())
        for name in ("d3d12.h", "windows.h", "DeferredRelease.h"):
            (tmp / name).write_text('#pragma once\n#include "swapchain_queue_idle_140_fake.h"\n')
        (tmp / "SysUtils.h").write_text('#pragma once\n' + safe_release_macro())
        executable = tmp / "probe"
        subprocess.run([
            "g++", "-std=c++20", "-pthread", "-fsanitize=address,undefined",
            "-fno-omit-frame-pointer", "-g", "-no-pie", "-I", td, "-I", str(ROOT / "tests"),
            str(ROOT / "tests/swapchain_interfaces_140.cpp"), "-o", str(executable),
        ], check=True)
        failures = []
        for name in wrappers:
            result = subprocess.run([str(executable), name], capture_output=True, text=True)
            if result.returncode or result.stderr:
                failures.append(f"{name} (exit {result.returncode}):\n{result.stderr}")
            else:
                print(f"PASS {name}: retained tear-offs, common pointers, unsupported aliases and final Release")
        assert not failures, "\n" + "\n".join(failures)


if __name__ == "__main__":
    run()
