"""Evaluate frozen predictors on independent NPZ triplets. No fitting here."""

import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from baselines import edit, extrapolate
from metrics import quality, excess
from student import load, predict
from gain import adaptive

HERE = Path(__file__).parent


def candidates():
    fit = load(HERE / "fit.json")
    assert (
        hashlib.sha256((HERE / "model.json").read_bytes()).hexdigest()
        == fit["model_sha256"]
    )
    net = load()
    gain = load(HERE / "gain.json")
    arms = {
        "pass1": lambda a, b: b,
        "double_delta": lambda a, b: (2 * b - a).clip(0, 1),
        "scalar": lambda a, b: (b + fit["scalar"] * (b - a)).clip(0, 1),
        "edit2": edit,
        "extrap2": extrapolate,
        "student": lambda a, b: predict(a, b, net),
        "adaptive": lambda a, b: adaptive(a, b, gain),
    }
    for name in fit["validation"]:
        if name != fit["chosen"]:
            other = load(HERE / (name + ".json"))
            arms[name] = lambda a, b, m=other: predict(a, b, m)
    return arms


def evaluate(src, p1, p2, mask=None):
    if p1.shape != src.shape or p2.shape != src.shape:
        raise ValueError("mismatched triplet")
    if src.ndim == 3:
        src, p1, p2 = src[None], p1[None], p2[None]
        if mask is not None:
            mask = mask[None]
    out, scores = {}, {}
    for name, fn in candidates().items():
        v = np.stack([fn(a, b) for a, b in zip(src, p1)]).astype("f")
        q = quality(v, p2, mask)
        absolute = np.abs(v - p2) * 255
        q["fraction_gt2"] = float(np.mean(absolute.max(-1) > 2))
        q["rgb_bias_abs"] = float(np.mean([abs(q["bias_" + k]) for k in "rgb"]))
        q["max_tile_bias"] = peak_bias(v - p2)
        q["extra_clipping"] = float(
            np.mean(((v == 0) | (v == 1)) & (p2 > 0) & (p2 < 1))
        )
        out[name] = v
        scores[name] = q
    return out, scores


def peak_bias(err):
    # Largest absolute signed mean over complete 16x16 tiles, per channel.
    t, h, w, c = err.shape
    if min(h, w) < 16:
        return None
    blocks = err[:, : h // 16 * 16, : w // 16 * 16].reshape(
        t, h // 16, 16, w // 16, 16, c
    )
    return float(np.max(np.abs(blocks.mean((2, 4)))) * 255)


def read(filename):
    with np.load(filename, allow_pickle=False) as arr:
        return (arr["src"], arr["p1"], arr["p2"], arr.get("mask"))


def mean_rows(rows):
    return {
        name: {
            metric: float(np.mean([r[name][metric] for r in rows]))
            for metric in rows[0][name]
            if all(r[name][metric] is not None for r in rows)
        }
        for name in rows[0]
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "root",
        type=Path,
        help="directory with test/*.npz and optionally motion/{object,wall}.npz",
    )
    p.add_argument("output", type=Path)
    args = p.parse_args()
    files = sorted((args.root / "test").glob("*.npz"))
    if not files:
        raise ValueError("no test triplets")
    report = {"model": load(HERE / "fit.json")["model_sha256"], "stills": {}}
    for f in files:
        _, q = evaluate(*read(f))
        report["stills"][f.stem] = q
    report["avg"] = mean_rows(list(report["stills"].values()))
    for method, q in report["avg"].items():
        print(
            method,
            *(
                round(q[k], 4)
                for k in (
                    "mae",
                    "p95",
                    "p99",
                    "grad_mae",
                    "rgb_bias_abs",
                    "fraction_gt2",
                )
            )
        )
    if (args.root / "motion").is_dir():
        obj = read(args.root / "motion/object.npz")
        wall = read(args.root / "motion/wall.npz")
        if not np.array_equal(obj[0][6:], wall[0][6:]):
            raise ValueError("matched tail required")
        a, qa = evaluate(*obj)
        b, qb = evaluate(*wall)
        report["motion"] = qa
        report["static"] = qb
        report["paired"] = {}
        m = obj[3][6:]
        for name in a:
            x, y = a[name][6:], b[name][6:]
            r, s = obj[2][6:], wall[2][6:]
            h = excess(x, y, r, s, m)
            h["per_frame"] = [
                float((np.abs((i - j) - (k - l))[mask] * 255).mean())
                for i, j, k, l, mask in zip(x, y, r, s, m)
            ]
            report["paired"][name] = h
            print(
                name,
                "motion MAE/temporal/revealed/paired",
                *(
                    round(qa[name][k], 4)
                    for k in ("mae", "temporal_mae", "revealed_mae")
                ),
                round(h["excess_mae"], 4)
            )
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
