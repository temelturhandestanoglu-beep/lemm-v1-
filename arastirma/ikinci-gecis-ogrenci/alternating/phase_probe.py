"""Secondary fixed-input parity probe. Run after freezing the student.
The normal stream is unchanged. Only this replay starts with B (zero A at reset).
"""

import argparse
import json
from pathlib import Path
import numpy as np
from .scenes import TEST, scene, warp, WARM
from .capture import Masked
from .score import load_models, base
from .metrics_roi import merge, dot
from .tahmin import tahmin


def reversed_run(net, c):
    history = [None, None]
    last = None
    ms = []
    others = []
    for t, x in enumerate(c["x"]):
        pass_id = (t + 1) % 2
        other = warp(last, c, t, t - 1) if t else np.zeros_like(x)
        inp = (x + other).clip(0, 1) if pass_id else x
        h = warp(history[pass_id], c, t, t - 2) if t >= 2 else None
        y = net(inp, h, t)
        history[pass_id] = y
        last = y - inp
        ms.append(last)
        others.append(other)
    return np.stack(ms), np.stack(others)


def correct(c, phase):
    p = base(c)
    for t in range(WARM, len(p)):
        r = c["age"][t] > 0
        x, m = c["x"][t, r], c["m"][t, r]
        p[t, r] = (x + m + tahmin(x, m, 1 + (t + phase) % 2)).clip(0, 1)
    return p


def measure(normal, reverse):
    out = {}
    for name, a, b in [
        ("transport", base(normal), base(reverse)),
        ("selected", correct(normal, 0), correct(reverse, 1)),
    ]:
        # Reference cancels exactly: ((a-Rj) - (b-Rj)) / 2 for j = 1,2.
        # Use the same frames, motion, seed and controls in both stream phases.
        diff = (a - b) * 127.5
        areas = {
            "opened": normal["exposed"],
            "light": normal["fast"],
            "fresh": normal["age"] == 1,
            "later": normal["age"] > 1,
            "age1_6": normal["age"] > 0,
        }
        out[name] = {}
        for k, m in areas.items():
            z = diff[m]
            out[name][k] = dict(total=dot(z, z), n=z.size)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("weights", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("--repo", type=Path, default=Path("../.."))
    p.add_argument(
        "--collect", type=Path, help="Aggregate existing phase and normal clips"
    )
    args = p.parse_args()
    load_models()
    folder = args.data / "opposite"
    if not args.collect:
        import torch

        torch.set_num_threads(2)
        folder.mkdir(exist_ok=True, parents=True)
        net = Masked(args.weights)
        for k in TEST:
            c = scene(k, repo=args.repo)
            m, o = reversed_run(net, c)
            np.savez(folder / f"{k}.npz", m=m, other=o)
            print(k, flush=True)
        return
    rows = []
    for k in TEST:
        c = scene(k, repo=args.repo)
        with np.load(args.data / "test" / f"{k}.npz", allow_pickle=False) as f:
            if not np.array_equal(c["x"], f["x"]):
                raise ValueError("mismatched playback")
            normal = dict(c, m=f["m"], other=f["other"])
        with np.load(folder / f"{k}.npz", allow_pickle=False) as g:
            reverse = dict(c, m=g["m"], other=g["other"])
        rows.append(measure(normal, reverse))
    out = {}
    for name in rows[0]:
        out[name] = {}
        for k in rows[0][name]:
            r = merge([x[name][k] for x in rows])
            out[name][k] = r["total"] / r["n"]
    args.collect.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
