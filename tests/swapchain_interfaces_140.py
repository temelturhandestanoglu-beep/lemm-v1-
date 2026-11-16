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
    return "\n".join(aliases + declarations), "\n\n".join(bodies)


def local_present(path):
    body = function(f"OptiScaler/{path}.cpp", "static HRESULT LocalPresent(")
    signature, _ = body.split("{", 1)
    forwarding = re.search(
        r"[ \t]+if \(pPresentParameters == nullptr\)\n"
        r"[ \t]+presentResult = pSwapChain->Present\([^\n]+\);\n"
        r"[ \t]+else\n[ \t]+presentResult = [^\n]+->Present1\([^\n]+\);", body
    ).group()
    owner = "    assert(nativeOwner == expectedOwner);\n" if path == MAIN else ""
    return signature + "{\n    HRESULT presentResult;\n" + owner + forwarding + "\n    return presentResult;\n}"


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
        for name in ("QueueIdle.h", "GpuFence.h", "GpuRetirement.h"):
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
