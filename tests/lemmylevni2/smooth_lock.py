"""Pin the baseline and the reviewed F5, XeFG, host and provider changes."""
from pathlib import Path
import subprocess
import runpy
import re

review = runpy.run_path(str(Path(__file__).resolve().with_name("timing_review217.py")))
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


# Restore the exact 2.1.12 code before applying all historical checks. Also pin the
# reviewed 2.1.13 output, so neither an extra edit nor a change inside a span is accepted.
EDITS_213 = {
    "OptiScaler/framegen/IFGFeature_Dx12.cpp": (
        "5b6cbf03ff8f0181c8e1304367301fc1ff647f43", "9a149f2c38cc5e4aa4da14f677e7ce7d3f5ef551",
        [(4, 4, 4, 5), (252, 252, 253, 256)]),
    "OptiScaler/framegen/xefg/XeFG_Dx12.cpp": (
        "21174292fef3325554e562ba66ca1c1bd7791d7b", "89adae5a2ddfe5636699d15ed9772b548e75e19e",
        [(2, 2, 2, 3), (472, 472, 473, 475), (1095, 1099, 1098, 1099), (1100, 1101, 1100, 1112), (1103, 1103, 1114, 1116), (1375, 1376, 1388, 1391), (1460, 1461, 1475, 1476), (1594, 1595, 1609, 1619), (1676, 1676, 1700, 1705), (1686, 1686, 1715, 1716), (1695, 1695, 1725, 1726), (1725, 1727, 1756, 1765), (2277, 2281, 2315, 2323), (2282, 2282, 2324, 2327), (2285, 2287, 2330, 2332)]),
    "OptiScaler/framegen/xefg/XeFG_Dx12.h": (
        "57cc87e2a896305c1132b19d06330c9877cb92c5", "e8211890fd9433fb35a501d6d0651a7d1d86eef9",
        [(35, 35, 35, 52)]),
    "tools/dx9-x86/host.cpp": (
        "2798a3d1fab492a296450583b603e3a154140388", "120b461138c4e0448c8cc8143bc84eb220d91389",
        [(18, 18, 18, 19), (295, 299, 296, 299)]),
    "tools/dx9-x86/proxy.cpp": (
        "113a91b387635345c1521fc67e65ec06fd635e75", "3815fa47c2aa60319f78dc879fd0d8c72b2cbbd9",
        [(16, 16, 16, 17), (126, 126, 127, 128), (140, 140, 142, 143), (174, 176, 177, 180), (177, 182, 181, 187), (217, 220, 222, 223)]),
    # 2.1.16 (owner's approval, 19 Dec 2026): the reviewed 2.1.13 edits plus the D3D10/D3D11 capture copies run
    # without the game's predicate (Unpredicated: the helper where 2.1.13 removed nine lines, and one line in each copy
    # path); the 2.1.13 blob was 23a21116.
    "tools/dx9-x86/proxy_dxgi.cpp": (
        "1afb3e44f0b3bfdcdfef4ed4e05693c48908d506", "9419d9b80057ee7c91d28cdcab0dfff6ebf7fa52",
        [(17, 17, 17, 18), (268, 277, 269, 292), (280, 283, 295, 296), (296, 296, 309, 310), (303, 304, 317, 323),
         (316, 316, 335, 336), (323, 324, 343, 346)]),
}
ADDED_213 = {'tools/dx9-x86/GpuCopy213.h': '4450375cd00b9c6a70e2cecdc04299e1152b3ebb', 'OptiScaler/dlssnr/FrameEvents213.h': 'dcfc32c9c9141e4695724e63b39c33961c5f725c'}
APPROVED.update({name: spec[1] for name, spec in EDITS_213.items()})

# 2.1.16: passive DX9 transfer timing only. Undo the reviewed insertions first,
# then verify the entire 2.1.13 blob before the original 2.1.12 reconstruction.
EDITS_216 = {
    "tools/dx9-x86/host.cpp": (
        "03227d091e2b9948103492f202da013ce0fc7eba",
        [(19, 19, 19, 20), (95, 95, 96, 98), (283, 283, 286, 288), (284, 284, 289, 291),
         (338, 338, 345, 347), (368, 368, 377, 380)]),
    "tools/dx9-x86/proxy.cpp": (
        "5ea46adbd339c09ea1aaa7c09d1c5dbfaa3b5047",
        [(17, 17, 17, 18), (128, 128, 129, 130), (171, 171, 173, 174), (218, 220, 221, 223),
         (221, 221, 224, 228), (223, 223, 230, 231), (224, 224, 232, 233)]),
}
APPROVED.update({name: spec[0] for name, spec in EDITS_216.items()})
ADDED_216 = {"tools/dx9-x86/Transfer216.h": "4a7e00318a95aedf8ac95c4a778983e203f90439"}


# Direct readback is opt-in. Restore the complete timing-only proxy before checking earlier edits.
READBACK_216 = {
    "tools/dx9-x86/proxy.cpp": (
        "c5e8b8eb89d277673a8c4465180bc96d535e6127",
        [(130, 130, 130, 137), (154, 155, 161, 162), (156, 156, 163, 164), (174, 174, 182, 184),
         (198, 198, 208, 241), (220, 220, 263, 268), (222, 223, 270, 275), (224, 224, 276, 277)]),
}
APPROVED.update({name: spec[0] for name, spec in READBACK_216.items()})


# Reconstruct each 4b70075 blob, including the old telemetry tap, before the historical checks.
EDITS_217 = {
    "tools/dx9-x86/proxy.cpp": (
        "c5e8b8eb89d277673a8c4465180bc96d535e6127", "702414f0130cadd214ccca8f2ebb4ec1379d7779",
        [(130, 130, 130, 137),
         (164, 164, 171, 173),
         (182, 182, 191, 192),
         (186, 186, 196, 208),
         (208, 208, 230, 232),
         (268, 269, 292, 292),
         (277, 278, 300, 307),
         (285, 286, 314, 315),
         (328, 328, 357, 369),
         (329, 329, 370, 371)]),
    "tools/dx9-x86/Transfer216.h": (
        "4a7e00318a95aedf8ac95c4a778983e203f90439", "70d5a10d32d747c0513dace75ad9f7be0dfb9e27",
        [(62, 63, 62, 64),
         (99, 100, 100, 101),
         (104, 105, 105, 107),
         (106, 107, 108, 110),
         (130, 131, 133, 134),
         (134, 135, 137, 138),
         (140, 141, 143, 150),
         (146, 147, 155, 157),
         (148, 148, 158, 162)]),
    "OptiScaler/dlssnr/FrameEvents213.h": (
        "84aadf8c957a802be7cc5acf94005744d39f28ae", "0c29a22607d4f90d41d34209d3fda947cdba2ccd",
        [(27, 27, 27, 28),
         (42, 43, 43, 44),
         (160, 161, 161, 164),
         (162, 162, 165, 167),
         (165, 165, 170, 175),
         (171, 171, 181, 183),
         (172, 172, 184, 185),
         (173, 174, 186, 200),
         (177, 181, 203, 209),
         (186, 191, 214, 220),
         (218, 219, 247, 248),
         (239, 240, 268, 269)]),
}
APPROVED["tools/dx9-x86/proxy.cpp"] = EDITS_217["tools/dx9-x86/proxy.cpp"][1]


def checked_oid(path):
    current, = git("hash-object", "--", path)
    return review["worktree_oid"](Path("."), path, current)


def checked_bytes(path):
    return review["reverse"](path, Path(path).read_bytes().replace(b"\r\n", b"\n"))


def restore_217(path, data):
    if path not in EDITS_217:
        return data
    old, new, spans = EDITS_217[path]
    if review["oid"](data) != new:
        raise SystemExit("Unreviewed 2.1.17 blob " + path)
    before = subprocess.check_output(["git", "cat-file", "blob", old]).splitlines(True)
    current = data.splitlines(True)
    for a, b, c, d in reversed(spans):
        current[c:d] = before[a:b]
    if current != before:
        raise SystemExit("Unexpected edits outside 2.1.17 spans " + path)
    return b"".join(current)


def restore_212(path):
    old, new, spans = EDITS_213[path]
    if checked_oid(path) != APPROVED[path]:
        raise SystemExit("Unreviewed source blob " + path)
    prior = subprocess.check_output(["git", "cat-file", "blob", old]).splitlines(True)
    actual = checked_bytes(path).splitlines(True)
    actual = restore_217(path, b"".join(actual)).splitlines(True)
    if path in READBACK_216:
        timed = subprocess.check_output(["git", "cat-file", "blob", EDITS_216[path][0]]).splitlines(True)
        for a, b, c, d in reversed(READBACK_216[path][1]):
            actual[c:d] = timed[a:b]
        if actual != timed:
            raise SystemExit("Unexpected edit outside reviewed readback spans " + path)
    if path in EDITS_216:
        before = subprocess.check_output(["git", "cat-file", "blob", new]).splitlines(True)
        for a, b, c, d in reversed(EDITS_216[path][1]):
            actual[c:d] = before[a:b]
        if actual != before:
            raise SystemExit("Unexpected edit outside reviewed 2.1.16 timing spans " + path)
    for a, b, c, d in reversed(spans):
        actual[c:d] = prior[a:b]
    if actual != prior:
        raise SystemExit("Unexpected edit outside reviewed 2.1.13 spans " + path)
    return b"".join(actual)


def git(*args):
    return subprocess.check_output(["git", *args]).decode().splitlines()


def rows(lines):
    return [line.split(" ", 1) for line in lines if line and not line.startswith("#")]


def check():
    recovered = {p: restore_212(p) for p in EDITS_213}
    for p, blob in {**ADDED_213, **ADDED_216}.items():
        if p == 'OptiScaler/dlssnr/FrameEvents213.h':
            # The three insertions only observe a retired event and pump it at the render entry.
            # Keep the original helper pinned byte-for-byte after reversing those exact additions.
            original = restore_217(p, checked_bytes(p))
            for insert in (b'#include "Hitch217.h"\n', b'    Hitch217::Observe(index, t.previous, e);\n',
                           b'    Hitch217::Poll(busy, drops);\n'):
                if original.count(insert) != 1:
                    raise SystemExit("Unexpected diagnostic insertions")
                original = original.replace(insert, b"")
            if original != subprocess.check_output(["git", "cat-file", "blob", blob]):
                raise SystemExit("Timing path changed")
        elif p in EDITS_217:
            original = restore_217(p, checked_bytes(p))
            if original != subprocess.check_output(["git", "cat-file", "blob", blob]):
                raise SystemExit("Unreviewed transfer helper")
        elif git("hash-object", "--", p) != [blob]:
            raise SystemExit("Changed helper " + p)
    for p in ["OptiScaler/framegen/IFGFeature_Dx12.cpp", "tools/dx9-x86/proxy.cpp", "tools/dx9-x86/proxy_dxgi.cpp"]:
        if recovered[p] != subprocess.check_output(["git", "show", BASE + ":" + p]):
            raise SystemExit("Mismatch against original FG source " + p)
    if Path("tests/lemmylevni2/provider-removal.txt").read_text().splitlines() != list(PROVIDER_REMOVAL):
        raise SystemExit("Provider-removal scope changed")
    baseline = rows(git("show", BASE + ":" + LOCK))
    # 2.1.11 only changes inventory diagnostics. Pin the surrounding code as well.
    def outside_probe(buf):
        a = buf.index(b"void StreamlineHooks::probeSLResourceTag(")
        b = buf.index(b"void StreamlineHooks::logSLTagInventoryDiagnostics(", a)
        return buf[:a], buf[b:]

    previous = subprocess.check_output(["git", "cat-file", "blob", "05f6c28e1b792cb98d146a90a20746ddf7ae4e1a"])
    source = checked_bytes("OptiScaler/hooks/Streamline_Hooks.cpp")
    if outside_probe(source) != outside_probe(previous):
        raise SystemExit("Streamline code outside the resource probe changed")
    # Only the format-aware resize block is allowed to differ. Pin both the new blob and the surrounding code.
    host = "tools/dx9-x86/host.cpp"
    original = subprocess.check_output(["git", "show", BASE + ":" + host])
    current = recovered[host]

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
        cooked = recovered[path]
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
    if len(baseline) != 142 or sum(a != b for a, b in zip(baseline, expected)) != 17:
        raise SystemExit("Unexpected protected file set")
    if rows(Path(LOCK).read_text(encoding="utf-8").splitlines()) != expected:
        raise SystemExit("Protection list does not match the approved changes")
    paths = [p for _, p in expected]
    hashes = git("hash-object", "--", *paths)
    if len(hashes) != len(paths):
        raise SystemExit("Incomplete FG hash list")
    hashes = [review["worktree_oid"](Path("."), p, got) for p, got in zip(paths, hashes)]
    if hashes != [blob for blob, _ in expected]:
        raise SystemExit("Protected file mismatch: " + str([p for (b, p), h in zip(expected, hashes) if b != h]))
    if git("diff", "--name-only", "HEAD", "--", *paths):
        raise SystemExit("Uncommitted protected files")
    changed = git("diff", "--name-only", BASE, review["restored_tree"](), "--", *paths)
    if sorted(changed) != sorted(APPROVED):
        raise SystemExit("Unexpected protected file diff")
    print("All 142 files pinned: 125 original, 17 reviewed differences; 1 opt-in readback + 2 timing edits + 6 earlier edits reversed, 3 helpers pinned")


if __name__ == "__main__":
    check()
