"""Frozen models only. Compute full-frame verification for transport and seeds,
then restrict application, quality, controls and error analysis to affected pixels.
"""

import argparse, json, hashlib
from pathlib import Path
import numpy as np
from .scenes import TEST, PAIRED, scene, WARM
from .metrics_roi import (
    full,
    full_summary,
    merge,
    region,
    packed,
    readable,
    trail,
    parity,
)
from .kernel import _params, _run
from baselines import extrapolate
from weights import SILVER_SHA

HERE = Path(__file__).resolve().parent


def load_models():
    info = json.loads((HERE / "freeze.json").read_text())
    for name, h in info["sha256"].items():
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != h:
            raise ValueError(name)
    models = json.loads((HERE / "models.json").read_text())
    return info["selected"], {name: _params(d) for name, d in models.items()}


def load_clip(root, k, repo, paired=False):
    path = root / ("paired" if paired else "test") / f"{k}.npz"
    with np.load(path, allow_pickle=False) as z:
        c = dict(z)
    if (
        k not in TEST
        or not np.array_equal(c["seeds"], [0, 1009, 2027])
        or not c["mask_on"]
        or str(c["teacher"]) != SILVER_SHA
        or int(c["id"]) != k
    ):
        raise ValueError("wrong experiment")
    if any(
        not np.array_equal(c[key], v)
        for key, v in scene(k, repo=repo, empty=paired).items()
    ):
        raise ValueError("unexpected inputs")
    return c


def base(c):
    return (c["x"] + c["m"] + c["other"]).clip(0, 1)


def predict(c, roi, models):
    x, m, one = c["x"], c["m"], c["p1"]
    # P1 here is also a standalone single-pass control. Its own t-1 history
    # has no dependency on P2. Proxy controls use the actual measured delta.
    yield "transport", base(c), c["other"]
    yield "pass1", one, None
    yield "double", (2 * one - x).clip(0, 1), None

    def extrap(a):
        return np.stack([extrapolate(p, b) for p, b in zip(x, a)])

    yield "extrap", extrap(one), None
    yield "twice_measured", (x + 2 * m).clip(0, 1), m
    yield "extrap_measured", extrap((x + m).clip(0, 1)), None
    for name, d in models.items():
        other = c["other"].copy()
        for t in range(WARM, len(x)):
            r = roi[t]
            other[t, r] = _run(x[t, r], m[t, r], d["AB"[t % 2]])
        pred = (x + m + other).clip(0, 1)
        if not np.array_equal(pred[~roi], base(c)[~roi]):
            raise AssertionError("leak outside mask")
        yield name, pred, other


def residuals(c, y):
    # Differences first at full precision of the teacher, products in FP64.
    return (y - c["r1"]) * 255, (y - c["r2"]) * 255


def case(c, models, control=None):
    roi = c["age"] > 0
    masks = {
        "fresh": c["age"] == 1,
        "opened": c["exposed"],
        "light": c["fast"],
        "later": c["age"] > 1,
        "age1_6": roi,
    }
    gt = []
    for j in ("1", "2"):
        p1 = c["first" + j]
        d = c["r" + j] - p1
        d[1::2] = p1[1::2] - c["x"][1::2]
        gt.append(d)
    if control is not None:
        if not np.array_equal(c["x"][c["exposed"]], control["x"][c["exposed"]]):
            raise ValueError("matched current pixels required")
        matched = iter(predict(control, roi, models))
    table = {}
    for name, y, d in predict(c, roi, models):
        errors = residuals(c, y)
        if not np.isfinite(y).all():
            raise ValueError("invalid predictions")
        missing = [(d - a) * 255 for a in gt] if d is not None else None
        s = {key: region(*errors, missing, m) for key, m in masks.items()}
        for j in range(2, 7):
            s[f"age{j}"] = packed(*errors, c["age"] == j)
        s["parity"] = parity(c, *errors)
        if control is not None:
            key, v, _ = next(matched)
            if name != key:
                raise ValueError("unaligned replay")
            s["trail"] = trail(c, errors, residuals(control, v))
        table[name] = s
    return dict(full=full(c, base(c)), table=table)


def report(rows):
    globe = merge([r["full"] for r in rows])
    result = {"check": full_summary(globe), "coverage": {}, "roi": {}}
    for name in rows[0]["table"]:
        res = {}
        for k in sorted(set.union(*[set(r["table"][name]) for r in rows])):
            s = merge([r["table"][name][k] for r in rows if k in r["table"][name]])
            res[k] = readable(s)
            if name == "transport" and k not in ("parity", "trail"):
                result["coverage"][k] = dict(
                    pixel_share=s["p"] / globe["p"],
                    error_share=s["cross"] / globe["cross"] if globe["cross"] else None,
                )
        result["roi"][name] = res
    return result


def summary(winner, by_id):
    if set(by_id) != set(TEST):
        raise ValueError("incomplete run")
    cases = {}
    rows = [by_id[k] for k in TEST]
    for k, one in zip(TEST, rows):
        q = report([one])
        cases[k] = dict(
            check=q["check"],
            fresh={n: v["fresh"]["cross"] for n, v in q["roi"].items()},
            opened={n: v["opened"]["cross"] for n, v in q["roi"].items()},
            light={n: v["light"]["cross"] for n, v in q["roi"].items()},
            age1_6={n: v["age1_6"]["cross"] for n, v in q["roi"].items()},
        )
    return dict(selected=winner, cases=cases, **report(rows))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--repo", type=Path, default=Path("../.."))
    args = p.parse_args()
    winner, models = load_models()
    rows = {}
    for k in TEST:
        c = load_clip(args.data, k, args.repo)
        control = load_clip(args.data, k, args.repo, True) if k in PAIRED else None
        rows[k] = case(c, models, control)
        print(k, flush=True)
    out = summary(winner, rows)
    args.out.write_text(json.dumps(out, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
