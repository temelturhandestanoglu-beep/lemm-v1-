"""Diagnostic only. Separate the measured and missing parts of each reference.
Nothing below is used to select the model, alter production pixels or call the NR.
"""

from pathlib import Path
import argparse, json
import numpy as np
from .score import load_models, load_clip
from .tahmin import tahmin
from .scenes import TEST, WARM
from .metrics_roi import dot, merge


def parts(c, t, r):
    x = c["x"][t, r]
    m = c["m"][t, r]
    carried = c["other"][t, r]
    pred = tahmin(x, m, 1 + t % 2)
    amt = []
    for j in ("1", "2"):
        first = c["first" + j][t, r]
        second = c["r" + j][t, r]
        A = first - x
        B = second - first
        measured, missing = (A, B) if t % 2 == 0 else (B, A)
        amt.append(
            dict(
                measured=measured,
                missing=missing,
                complement=second - x - m,
                reference=second,
            )
        )

    def cross(a, b):
        return dot(a * 255, b * 255)

    q, s = amt
    result = dict(
        n=m.size,
        measured=cross(m - q["measured"], m - s["measured"]),
        transport_missing=cross(carried - q["missing"], carried - s["missing"]),
        predicted_missing=cross(pred - q["missing"], pred - s["missing"]),
        with_exact_missing=cross(
            (x + m + q["missing"]).clip(0, 1) - q["reference"],
            (x + m + s["missing"]).clip(0, 1) - s["reference"],
        ),
    )
    return result, dict(
        x=x,
        measured=m,
        carried=carried,
        predicted=pred,
        **{k: (q[k] + s[k]) * 0.5 for k in ("missing", "complement", "reference")}
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--repo", type=Path, default=Path("../.."))
    args = p.parse_args()
    load_models()
    rows = {}
    for k in TEST:
        c = load_clip(args.data, k, args.repo)
        for t in range(WARM, len(c["x"])):
            for name, r in (
                ("opened", c["exposed"][t]),
                ("light", c["fast"][t]),
                ("later", c["age"][t] > 1),
            ):
                if r.any():
                    row, _ = parts(c, t, r)
                    rows.setdefault(name + "_" + "AB"[t % 2], []).append(row)
        if k == 27:
            _, values = parts(c, 3, c["age"][3] == 1)
            example = {
                name: (v.mean(axis=0, dtype="f8") * 255).tolist()
                for name, v in values.items()
            }
            example["pixels"] = len(values["x"])
    out = {"diagnostic_palette_frame3": example}
    for name, group in rows.items():
        d = merge(group)
        n = d.pop("n")
        out[name] = dict(pixels=n // 3, **{k: v / n for k, v in d.items()})
    args.out.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
