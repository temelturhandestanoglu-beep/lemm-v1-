"""Post-freeze diagnostics. Do not refit or change any model or route here."""

import argparse, json
from pathlib import Path
import numpy as np
from .scenes import TEST, WARM
from .score import load_clip, load_models, base
from .tahmin import tahmin
from .metrics_roi import merge, readable, packed


def check(c):
    raw = base(c)
    y = raw.copy()
    roi = c["age"] > 0
    weak = np.max(np.abs(c["m"]), axis=-1) <= 1 / 255
    dark = np.max(c["x"], axis=-1) <= 0.05
    for t in range(WARM, len(y)):
        w = roi[t]
        x = c["x"][t, w]
        m = c["m"][t, w]
        y[t, w] = (x + m + tahmin(x, m, 1 + t % 2)).clip(0, 1)
    groups = {"weak": weak, "strong": ~weak, "dark": dark, "other": ~dark}
    out = {}
    for area, r in (("age1_6", roi), ("opened", c["exposed"])):
        for label, s in groups.items():
            for name, v in (("transport", raw), ("selected", y)):
                out[area + "_" + label + "_" + name] = packed(
                    (v - c["r1"]) * 255, (v - c["r2"]) * 255, r & s
                )
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--repo", type=Path, default=Path("../.."))
    args = p.parse_args()
    load_models()
    rows = [check(load_clip(args.data, k, args.repo)) for k in TEST]
    out = {k: readable(merge([r[k] for r in rows])) for k in rows[0]}
    x = np.full(3, 0.5, "f")
    out["gray50_zero_delta_codes"] = {
        k: (255 * tahmin(x, np.zeros_like(x), k)).tolist() for k in ("A", "B")
    }
    args.out.write_text(json.dumps(out, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
