"""Verify the original manifest and the Smooth change and two read-only F5 view headers, including after E4 composition."""
from pathlib import Path
import subprocess
import re

BASE = "93a482092afdccdf755eb90e1071276b0b96eb03"
LOCK = "tests/lemmylevni2/fg-korunan.txt"
APPROVED = {
    "OptiScaler/framegen/xefg/XeFG_Dx12.cpp": "8f47f3b8df21221364fba5aced6347023e0ff16e",
    "OptiScaler/framegen/xefg/XeFG_Dx12.h": "e9c8f79e2be9093851f2a2d9f8d31f46200bad74",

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
    baseline = rows(git("show", BASE + ":" + LOCK))
    # Only allow the reviewed insertions. Removing them must yield the original files byte for byte.
    for suffix, count in (("h", 2), ("cpp", 4)):
        path = "OptiScaler/framegen/xefg/XeFG_Dx12." + suffix
        raw = subprocess.check_output(["git", "show", BASE + ":" + path])
        cooked = Path(path).read_bytes().replace(b"\r\n", b"\n")
        stripped, n = re.subn(rb"^ *// LEMMY_HUD213_BEGIN\n.*?^ *// LEMMY_HUD213_END\n", b"", cooked, flags=re.M | re.S)
        if n != count or stripped != raw:
            raise SystemExit("Unapproved change outside HUD inserts: " + path)
    expected = [[APPROVED.get(path, blob), path] for blob, path in baseline]
    if len(baseline) != 142 or sum(a != b for a, b in zip(baseline, expected)) != 8:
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
    print("All 142 files pinned: 134 original, four Smooth blobs, two view headers and two HUD insertions")


if __name__ == "__main__":
    check()
