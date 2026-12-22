"""NumPy stage costs on the actual regions. Does not benchmark the NR engine."""

import json, argparse, time
from pathlib import Path
import numpy as np
from .tahmin import tahmin
from .scenes import TEST, WARM
from .score import load_models
from baselines import extrapolate


def time_cases(samples):
    costs = {}
    counts = []
    for t, x, m, o, one, area in samples:
        counts.append(int(area.sum()))
        a, b = x[area], m[area]
        phase = t % 2 + 1

        def run():
            return (x + m + o).clip(0, 1)

        def selected():
            q = run()
            q[area] = (x[area] + m[area] + tahmin(x[area], m[area], phase)).clip(0, 1)
            return q

        cases = {
            "transport_add": run,
            "packed_only": lambda: tahmin(a, b, phase),
            "add_gather_infer_scatter": selected,
            "double": lambda: (2 * one - x).clip(0, 1),
            "extrap": lambda: extrapolate(x, one),
        }
        for name, fn in cases.items():
            v = fn()
            if not np.isfinite(v).all():
                raise ValueError(name)
            times = []
            for i in range(3):
                start = time.perf_counter_ns()
                _ = fn()
                times.append((time.perf_counter_ns() - start) / 1e6)
            costs.setdefault(name, []).append(np.median(times))
    return {
        "pixels_mean": float(np.mean(counts)),
        "frames": len(counts),
        "times_ms": {
            k: dict(median=float(np.median(v)), p95=float(np.percentile(v, 95)))
            for k, v in costs.items()
        },
    }


def samples(data, key):
    for k in TEST:
        with np.load(data / "test" / f"{k}.npz", allow_pickle=False) as f:
            x, m, o, one = f["x"], f["m"], f["other"], f["p1"]
            mask = f["age"] == 1 if key == "fresh" else f["age"] > 0
        for t in range(WARM, len(x)):
            yield t, x[t], m[t], o[t], one[t], mask[t]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    name, _ = load_models()
    result = {"name": name, "platform": "CPU NumPy; not a GPU or game measurement"}
    for key in ("fresh", "age1_6"):
        result[key] = time_cases(samples(args.data, key))
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
