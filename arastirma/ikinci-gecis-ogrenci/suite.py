"""Score five held-out triplets. No fitting, clipping, frame selection or image export.

Run python suite.py DIRECTORY --threshold T > report.json. T is required and
measured in 0–255 codes. fraction_gt counts pixels with max RGB error strictly
greater than T. Pooled PSNR uses one MSE over all RGB samples. Exact agreement
gives infinite PSNR, represented as null and exact=true in JSON.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from score import candidates as models


def candidates():
    return models(Path(__file__).resolve().parent / "large")


SOURCES = ("witcher3", "waw", "chess", "station", "snow")


def check(x, label, shape=None):
    if (
        x.dtype != np.float32
        or x.ndim not in (3, 4)
        or x.shape[-1] != 3
        or not x.size
        or not (x.min() >= 0 and x.max() <= 1)
    ):
        raise ValueError(f"{label}: need nonempty finite float32 HWC/THWC RGB in [0,1]")
    if shape is not None and x.shape != shape:
        raise ValueError(f"{label}: expected {shape}, got {x.shape}")


def triplet(path):
    keys = ("src", "p1", "p2")
    with np.load(path, allow_pickle=False) as z:
        if any(z.files.count(k) != 1 for k in keys):
            raise ValueError(f"{path.name}: need src, p1 and p2 exactly once")
        frames = [z[k] for k in keys]
    digest = hashlib.sha256()
    digest.update(str(frames[0].shape).encode("ascii"))
    for key, x in zip(keys, frames):
        check(x, f"{path.name} {key}", frames[0].shape)
        digest.update(memoryview(np.ascontiguousarray(x, dtype="<f4")).cast("B"))
        x.flags.writeable = False
    return [x[None] if x.ndim == 3 else x for x in frames], digest.hexdigest()


def summary(sums):
    pixels, absolute, squared, count = sums
    return dict(
        pixels=pixels,
        mae=absolute / (3 * pixels),
        psnr_db=(
            None if squared == 0 else 10 * math.log10(255**2 * 3 * pixels / squared)
        ),
        exact=squared == 0,
        fraction_gt=count / pixels,
    )


def evaluate(directory, threshold):
    directory = Path(directory)
    if not 0 <= threshold <= 255:
        raise ValueError("threshold must be finite in [0,255]")
    expected = {s + ".npz" for s in SOURCES}
    if {f.name for f in directory.iterdir() if f.suffix.lower() == ".npz"} != expected:
        raise ValueError(f"expected exactly {sorted(expected)}")
    arms = candidates()
    totals = {name: [0, 0.0, 0.0, 0] for name in arms}
    rows, hashes = {}, {}
    for source in SOURCES:
        clips, hashes[source] = triplet(directory / (source + ".npz"))
        rows[source] = {}
        for name, fn in arms.items():
            sums = [0, 0.0, 0.0, 0]
            for src, first, target in zip(*clips, strict=True):
                pred = np.asarray(fn(src, first))
                check(pred, f"{source} {name}", target.shape)
                # Same code scaling as metrics.py, then float64 accumulation.
                err = np.abs(
                    (pred * np.float32(255)).astype("f8") - target * np.float32(255)
                )
                sums[0] += err.size // 3
                sums[1] += float(err.sum())
                sums[2] += float(np.sum(err * err))
                sums[3] += int(np.count_nonzero(err.max(axis=-1) > threshold))
            rows[source][name] = summary(sums)
            totals[name] = [a + b for a, b in zip(totals[name], sums)]
    return dict(
        threshold_codes=threshold,
        triplet_sha256=hashes,
        sources=rows,
        pooled={name: summary(s) for name, s in totals.items()},
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument(
        "--threshold",
        type=float,
        required=True,
        help="Strict per-pixel max RGB error in 0–255 codes",
    )
    args = p.parse_args()
    report = evaluate(args.directory, args.threshold)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
