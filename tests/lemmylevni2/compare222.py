"""Offline operation counts for 2.2.1 and the checkout. No game/driver timing is simulated.

Use --baseline DIR for a separate 2.2.1 tree in shallow clones; otherwise the
original files come from the pinned commit in the local git object store.
"""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "f17dd898831cc2cecc59f5cb239c76c3a0a3420b"
FILES = {
    "menu/menu_common.cpp": "1e58878ae6f8304d4e2614060fd4e1b51294f54b7d2f9c9639ff05a118d4c1ed",
    "framegen/IFGFeature.cpp": "44fcf1ab95c99e6772cced84f8d6513cce2e8103959749798546e4d6391ea111",
    "framegen/xefg/XeFG_Dx12.h": "3ddc33e87646e5b525cc20848ff0c8c23d5db2a7126de54c7124ad1efe2391b4",
    "framegen/xefg/XeFG_Dx12.cpp": "b5ab990f3ed938c6b8884fbba3f1a0622ebe3cd2ee51d6381244d839ef5d70f7",
    "dlssnr/amd/PresentExperimental.h": "e8bddc14238b179cfe0a2b2e849ae132ca46edc004182fe9f73cf6b879a1f793",
    "dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp":
        "afca064e7c291ba1a7ce105de24d774c5fe44e00050ecd6a19c98ed361940ff6",
}


def read(tree, baseline):
    for rel, digest in FILES.items():
        path = "OptiScaler/" + rel
        raw = ((tree / path).read_bytes() if tree else subprocess.check_output(
            ["git", "show", f"{BASE}:{path}"], cwd=ROOT)).replace(b"\r\n", b"\n")
        if baseline and hashlib.sha256(raw).hexdigest() != digest:
            raise SystemExit(f"Unexpected baseline: {path}")
        yield raw.decode("utf-8-sig")


def cut(source, start, end):
    i = source.index(start)
    return source[i:source.index(end, i + len(start))]


def build(tree, baseline):
    menu, fg, fields, xe, flow, nr = read(tree, baseline)
    # Use the same scripted inputs for both versions. No inverse patch on the candidate.
    sections = {
        "SLIDER": cut(menu, "void MenuCommon::RenderFGModeSlider(", "\n}").replace("MenuCommon::", "")+"\n}",
        "FIELDS": cut(fields, "struct CountChange", "std::unique_ptr<DI_Dx12>"),
        "PAUSE": cut(fg, "bool IFGFeature::IsPaused()", "bool IFGFeature::IsDispatched()"),
        "UPDATE": cut(fg, "void IFGFeature::UpdateTarget()", "UINT64 IFGFeature::FrameCount()"),
        "ACTIVE": cut(fg, "bool IFGFeature::IsActive()", "void IFGFeature::Disable()"),
        "EVALUATE": cut(xe[xe.index("void XeFG_Dx12::EvaluateState("):], "bool armedHere", "\n}"),
        "DISPATCH": cut(xe, "_dynamicActive = dynamic;", "if (!_haveHudless.has_value())"),
        "MOTION": cut(flow, "void RecordMotion(", "// With neural off only"),
        "TIMEOUT": cut(nr, "constexpr uint64_t kSlotWaitNs", "\n"),
        "WAITHELPER": cut(nr, "static VkResult WaitSlot222(", "\n}")+"\n}" if "WaitSlot222(" in nr else "",
        "WAIT": cut(nr, "const VkResult waited = call", "if (waited == VK_TIMEOUT)"),
    }
    template = (HERE / "compare222.in").read_text(encoding="utf-8")
    for key, value in sections.items():
        template = template.replace(f"@{key}@", value.replace("IFGFeature::", ""))
    return template


def run(tree, label, baseline, sanitize):
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "compare"
        flags = ["-std=c++20", "-Wall", "-Wextra", "-Werror", "-O2"]
        if sanitize:
            flags += ["-no-pie", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
        subprocess.run(["g++", *flags, "-x", "c++", "-", "-o", str(binary)],
                       input=build(tree, baseline), text=True, check=True)
        result = subprocess.check_output([str(binary)], text=True)
    print(label, result, sep="\n", end="", flush=True)
    return {k: list(map(int, values)) for k, *values in (line.split() for line in result.splitlines())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--candidate", type=Path, default=ROOT)
    parser.add_argument("--sanitize", action="store_true")
    args = parser.parse_args()
    a = run(args.baseline, "2.2.1", True, args.sanitize)
    b = run(args.candidate, "candidate", False, args.sanitize)
    # P95 is nearest-rank over the number of guarded evaluation steps per
    # complete transition. A step is not an independently measured GPU frame.
    for case in ("xe_accepted", "xe_refused"):
        changes = 1024 * (42 + 5)
        stable = 1024 * 7
        success = case == "xe_accepted"
        old_steps, new_steps = (23, 12) if success else (11, 0)
        assert a[case] == [changes, changes * (1 + success), old_steps, old_steps, stable], case
        assert b[case] == [changes, changes * success, new_steps, new_steps, stable], case
    # 46 valid F5, 10 valid optical-flow, 8 invalid records per 64 visits.
    valid_f5, valid_of, invalid = (n * 4096 for n in (46, 10, 8))
    assert a["motion"] == [valid_f5, valid_of, invalid, valid_f5 + invalid, valid_f5]
    assert b["motion"] == [valid_f5, valid_of, invalid, invalid, 0]
    # Status queries are additional API calls. A completed fence need not have blocked.
    assert a["fence"] == [131072, 0, 98304, 8192, 8192]
    assert b["fence"] == [24576, 131072, 0, 8192, 8192]
    print("PASS compare222: operation counts and invariants, no GPU or gameplay timings")
