#!/usr/bin/env python3
"""Run connected FG create, release and resize hooks with counted SDK/DXGI boundaries."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from test_custom_fg_runtime import block

ROOT = Path(__file__).resolve().parents[1]
CASES = ("reuse", "window", "queue", "retry", "retry-fails", "retire-fails", "context-live",
         "wait-fails", "live-window", "live-resize-fails", "other-provider", "wrong-provider", "preserve-off",
         "zero-base", "queue-alias", "foreign-ref", "late-foreign-ref", "next-after-refusal",
         "second-wait-fails", "mode-switch", "nested", "wrapper-lock", "mutex-off")


def run(out, source_ref=None, cases=CASES):
    out.mkdir(parents=True, exist_ok=True)
    hashes = {}
    def read(path):
        data = (subprocess.check_output(["git", "show", f"{source_ref}:{path}"], cwd=ROOT)
                if source_ref else (ROOT / path).read_bytes())
        hashes[path] = hashlib.sha256(data).hexdigest()
        return data.decode()

    hooks = read("OptiScaler/hooks/FG_Hooks.cpp")
    lower = read("OptiScaler/framegen/IFGFeature_Dx12.cpp")
    header = read("OptiScaler/hooks/FG_Hooks.h")
    lifecycle = read("OptiScaler/framegen/lifecycle/FrameLifecycleDx12.h")
    mutex = read("OptiScaler/OwnedMutex.h")
    parts = {}
    parts["MUTEX"] = mutex[mutex.index("class OwnedMutex"):]
    parts["SCOPES"] = lifecycle[lifecycle.index("namespace OwnerScopes"):]
    parts["LOWER"] = "\n".join(block(lower, f"bool IFGFeature_Dx12::{api}(")
                              for api in ("CreateSwapchain", "CreateSwapchain1"))
    names = ["bool FGHooks::IsSecondWindow(", "HRESULT FGHooks::CreateSwapChain(",
             "HRESULT FGHooks::CreateSwapChainForHwnd(", "void FGHooks::SetFGSwapchain(",
             "ULONG FGHooks::hkFGRelease(", "HRESULT FGHooks::hkResizeBuffers(", "HRESULT FGHooks::hkResizeBuffers1("]
    parts["HOOKS"] = "\n".join(block(hooks, name) for name in names)
    parts["FLAGS"] = "\n".join(line for line in header.splitlines() if "inline static" in line and
                              ("_skipResize" in line or "_resizeMutex" in line))
    parts["RETENTION"] = block(hooks, "namespace FGRetention") if "namespace FGRetention" in hooks else ""
    parts["RESIZE"] = block(hooks, "struct ResizeScope") + ";" if "struct ResizeScope" in hooks else ""
    code = (ROOT / "tests/fg_retained116.cpp.in").read_text()
    for name, part in parts.items():
        code = code.replace("// @" + name + "@", part)
    records = []
    with tempfile.TemporaryDirectory() as temp:
        src = Path(temp) / "probe.cpp"
        exe = Path(temp) / "probe"
        src.write_text(code)
        cmd = ["g++", "-std=c++20", "-pthread", "-fsanitize=address,undefined", "-no-pie",
               "-I", str(ROOT / "OptiScaler"), str(src), "-o", str(exe)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        (out / "compile.log").write_text(result.stdout + result.stderr)
        if result.returncode == 0:
            for api in ("legacy", "hwnd"):
                for case in cases:
                    try:
                        result = subprocess.run([str(exe), api, case], capture_output=True, text=True, timeout=4)
                        status, log = result.returncode, result.stdout + result.stderr
                    except subprocess.TimeoutExpired:
                        status, log = 124, "four-second watchdog expired"
                    records.append(dict(api=api, case=case, status=status, output=log))
    passed = bool(records) and all(row["status"] == 0 for row in records)
    (out / "results.json").write_text(json.dumps(dict(passed=passed, source_ref=source_ref,
        source_sha256=hashes, command=cmd, cases=records), indent=2) + "\n")
    for row in records:
        if row["status"]:
            print(row["api"], row["case"], row["output"].strip())
    print(f"{sum(r['status']==0 for r in records)} / {len(records)} passed")
    return passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--source-ref")
    args = parser.parse_args()
    raise SystemExit(0 if run(args.out, args.source_ref) else 1)
