"""Numerical, not performance, check of three standalone shaders against NumPy.

Set CXX, CXXFLAGS, VK_LIBS and GLSLC for a nonstandard Vulkan SDK.
"""

from pathlib import Path
import json
import os
import shlex
import subprocess
import tempfile
import numpy as np
from score import candidates

HERE = Path(__file__).resolve().parent


def run(work, model_dir=HERE):
    exe = work / "check"
    subprocess.run(
        [
            os.environ.get("CXX", "g++"),
            "-O2",
            "-std=c++17",
            *shlex.split(os.environ.get("CXXFLAGS", "")),
            str(HERE / "check.cpp"),
            "-o",
            str(exe),
            *shlex.split(os.environ.get("VK_LIBS", "-lvulkan")),
        ],
        check=True,
    )
    tests = [(1, 1), (135, 77), (320, 320), (2560, 1440), (3840, 2160)]
    arms = candidates(model_dir)
    results = []
    for name, key in [
        ("student", "student"),
        ("scalar", "scalar"),
        ("gain", "adaptive"),
    ]:
        spv = work / (name + ".spv")
        subprocess.run(
            [
                os.environ.get("GLSLC", "glslc"),
                "--target-env=vulkan1.2",
                "-O",
                str(model_dir / (name + ".comp")),
                "-o",
                str(spv),
            ],
            check=True,
        )
        rng = np.random.default_rng(2299)
        for w, h in tests:
            src = rng.random((h, w, 4), dtype="f")
            p1 = rng.random((h, w, 4), dtype="f")
            p1[::3, :, :3] = src[::3, :, :3]
            src.tofile(work / "s.f32")
            p1.tofile(work / "p.f32")
            ret = subprocess.run(
                [
                    str(exe),
                    str(spv),
                    str(w),
                    str(h),
                    str(work / "s.f32"),
                    str(work / "p.f32"),
                    str(work / "out.f32"),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            out = np.fromfile(work / "out.f32", dtype="f").reshape(h, w, 4)
            if not np.array_equal(out[..., 3], p1[..., 3]):
                raise ValueError("alpha changed")
            worst = 0.0
            for y in range(0, h, 96):
                # Give the 15-feature predictor its real neighbours at stripe edges.
                lo, hi = max(0, y - 4), min(h, y + 96 + 4)
                a, b = src[lo:hi, :, :3], p1[lo:hi, :, :3]
                ref = arms[key](a, b)[y - lo : min(y + 96, h) - lo]
                err = np.abs(out[y : y + 96, :, :3] - ref) * 255
                if not np.isfinite(err).all() or err.max() > 0.002:
                    raise ValueError((key, w, h, err.max()))
                worst = max(worst, float(err.max()))
            results.append(
                dict(
                    shader=name,
                    w=w,
                    h=h,
                    worst_code=worst,
                    alpha_exact=True,
                    device=ret.stdout.split(" repeats=")[0].strip(),
                )
            )
            print(results[-1], flush=True)
    return results


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--silver", action="store_true")
    args = p.parse_args()

    with tempfile.TemporaryDirectory() as td:
        results = run(Path(td), HERE / "large" if args.silver else HERE)
    args.output.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
