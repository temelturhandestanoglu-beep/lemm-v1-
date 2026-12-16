"""Pin the baseline and the reviewed F5, XeFG, host and provider changes."""
from pathlib import Path
import subprocess
import re

BASE = "93a482092afdccdf755eb90e1071276b0b96eb03"
LOCK = "tests/lemmylevni2/fg-korunan.txt"
# Frozen pre-rejection blobs. Restore only the reviewed count-related edits before checking HUD inserts.
# Zero-based, half-open line spans in (old start, old end, new start, new end) order.
COUNT_EDITS = {
    "h": ("e9c8f79e2be9093851f2a2d9f8d31f46200bad74", [(2, 2, 2, 3), (50, 50, 51, 68)]),
    "cpp": ("78837d1cfdc6f6d680dc1f13851d06fbc26e4ba1", [
        (789, 792, 789, 789), (798, 798, 795, 797),  # first init
        (931, 934, 930, 930), (940, 940, 936, 938),  # second init
        (979, 979, 977, 980), (1034, 1035, 1035, 1036),  # activation guards
        (1280, 1298, 1281, 1327), (1310, 1310, 1339, 1341),  # setter and fatal exit
        (2069, 2069, 2100, 2104),  # no UI tags on a failed swapchain
    ]),
}
PROVIDER_REMOVAL = {
    "OptiScaler/framegen/dlssg/DLSSG_Common.cpp": "90abc88c285e4bd3675e12d31417fcb27bbad931",
    "OptiScaler/hooks/Streamline_Hooks.cpp": "7af7fcc2fb4b9b9760f9def82447cf765e517f29",
    "OptiScaler/low_latency/input/input_common.cpp": "c177b01dfdd03e0f95819143ec716f7798e70c0c",
    "OptiScaler/low_latency/input/input_common.h": "6b9fcd6c3d5fca365749396dfda3a50e89b87ee0",
    "OptiScaler/wrapped/wrapped_swapchain.cpp": "0f8ef7318720b1a30964b65965fa0e2426d96caf",
}
APPROVED = {
    **PROVIDER_REMOVAL,
    "tools/dx9-x86/host.cpp": "2798a3d1fab492a296450583b603e3a154140388",
    "OptiScaler/framegen/xefg/XeFG_Dx12.cpp": "21174292fef3325554e562ba66ca1c1bd7791d7b",
    "OptiScaler/framegen/xefg/XeFG_Dx12.h": "57cc87e2a896305c1132b19d06330c9877cb92c5",

    "OptiScaler/dlssnr/amd/F5Flow.h": "ea1dd27a0da6a74503130233a449d55c34e21ee5",
    "OptiScaler/legacy_motion/motion/OpticalFlow_Dx12.h": "8bbe7cc2e5d2246ab24f898fef091e47e4d4727a",
    "OptiScaler/legacy_motion/motion/OpticalFlow_Hlsl.h": "c43f84b70bef8a3d45cd898c8eb87e86dac79b4d",
    "OptiScaler/legacy_motion/native/F5LowShaderBytecode.h": "3aaee05e85a7c49b1e6779f24cabad1a66d284b1",
    "OptiScaler/legacy_motion/native/F5MatchShader.json": "8fe52d132b28ae9ec75281e138d4567f7347f14a",
    "OptiScaler/legacy_motion/native/F5SmoothShader.json": "80d030ca457832a3f74aceb5d20838b0b6661599",
}


def git(*args):
    return subprocess.check_output(["git", *args]).decode().splitlines()


def rows(lines):
    return [line.split(" ", 1) for line in lines if line and not line.startswith("#")]


def check():
    if Path("tests/lemmylevni2/provider-removal.txt").read_text().splitlines() != list(PROVIDER_REMOVAL):
        raise SystemExit("Provider-removal scope changed")
    baseline = rows(git("show", BASE + ":" + LOCK))
    # 2.1.11 only changes inventory diagnostics. Pin the surrounding code as well.
    def outside_probe(buf):
        a = buf.index(b"void StreamlineHooks::probeSLResourceTag(")
        b = buf.index(b"void StreamlineHooks::logSLTagInventoryDiagnostics(", a)
        return buf[:a], buf[b:]

    previous = subprocess.check_output(["git", "cat-file", "blob", "05f6c28e1b792cb98d146a90a20746ddf7ae4e1a"])
    source = Path("OptiScaler/hooks/Streamline_Hooks.cpp").read_bytes().replace(b"\r\n", b"\n")
    if outside_probe(source) != outside_probe(previous):
        raise SystemExit("Streamline code outside the resource probe changed")
    # Only the format-aware resize block is allowed to differ. Pin both the new blob and the surrounding code.
    host = "tools/dx9-x86/host.cpp"
    original = subprocess.check_output(["git", "show", BASE + ":" + host])
    current = Path(host).read_bytes().replace(b"\r\n", b"\n")

    def outside_resize(buf):
        a = buf.index(b"        else\n        {\n            DXGI_SWAP_CHAIN_DESC1 desc {};")
        b = buf.index(b"        built = true;", a)
        return buf[:a], buf[b:]

    if outside_resize(original) != outside_resize(current):
        raise SystemExit("Unexpected host change outside resize")
    # Only allow the reviewed insertions. Removing them must yield the original files byte for byte.
    for suffix, count in (("h", 2), ("cpp", 4)):
        path = "OptiScaler/framegen/xefg/XeFG_Dx12." + suffix
        raw = subprocess.check_output(["git", "show", BASE + ":" + path])
        cooked = Path(path).read_bytes().replace(b"\r\n", b"\n")
        blob, spans = COUNT_EDITS[suffix]
        prior = subprocess.check_output(["git", "cat-file", "blob", blob]).splitlines(True)
        restored = cooked.splitlines(True)
        for a, b, c, d in reversed(spans):
            restored[c:d] = prior[a:b]
        if restored != prior:
            raise SystemExit("Unexpected change outside XeFG count handling: " + path)
        cooked = b"".join(restored)
        stripped, n = re.subn(rb"^ *// LEMMY_HUD213_BEGIN\n.*?^ *// LEMMY_HUD213_END\n", b"", cooked, flags=re.M | re.S)
        if n != count or stripped != raw:
            raise SystemExit("Unapproved change outside HUD inserts: " + path)
    expected = [[APPROVED.get(path, blob), path] for blob, path in baseline]
    if len(baseline) != 142 or sum(a != b for a, b in zip(baseline, expected)) != 14:
        raise SystemExit("Unexpected protected file set")
    if rows(Path(LOCK).read_text(encoding="utf-8").splitlines()) != expected:
        raise SystemExit("Protection list does not match the approved changes")
    paths = [p for _, p in expected]
    hashes = git("hash-object", "--", *paths)
    if hashes != [blob for blob, _ in expected]:
        raise SystemExit("Protected file mismatch: " + str([p for (b, p), h in zip(expected, hashes) if b != h]))
    changed = git("diff", "--name-only", BASE, "--", *paths)
    if sorted(changed) != sorted(APPROVED):
        raise SystemExit("Unexpected protected file diff")
    print("All 142 files pinned: 128 original, five provider removals, four Smooth blobs, two view headers, two XeFG HUD/count files and one host resize")


if __name__ == "__main__":
    check()
