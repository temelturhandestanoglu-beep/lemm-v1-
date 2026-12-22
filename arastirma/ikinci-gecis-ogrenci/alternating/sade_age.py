"""Age diagnostics, training sources ONLY. No holdout data or model fitting API."""

from pathlib import Path
import argparse
import numpy as np
from .scenes import TRAIN
from .input_gate import Motion
from .sade_run import motion_train, step_train, external, backward, SHA
from .gate_report import to_json

L = 12
ROLENAMES = ("A_fresh", "B_fresh", "A_held", "B_held", "clean_B", "A_all", "B_all")


def histories(c):
    """Indices of the SAME visible, unchanged background points across all 12 ages."""
    path = c["path"][:, 0]
    h, w = c["x"].shape[1:3]
    batches = []
    for t in np.where(c["exposed"].any(axis=(1, 2)))[0]:
        y, x = np.nonzero(c["exposed"][t])
        u = np.arange(t, t + L)[None, :]
        assert u.max() < len(path)
        delta = path[u] - path[t]
        yy = (y[:, None] + delta[..., 1]) % h
        xx = (x[:, None] + delta[..., 0]) % w
        val = c["x"][u, yy, xx]
        ok = (val == val[:, :1]).all(axis=(1, 2)) & ~c["fg"][u, yy, xx].any(axis=1)
        batches.append(np.stack((np.broadcast_to(u, yy.shape), yy, xx), -1)[ok])
    index = np.concatenate(batches, 0)
    assert len(index) and (np.diff(index[..., 0], axis=1) == 1).all()
    return tuple(index[..., j] for j in range(3))


def cohort(mod, cache, k, start):
    if k not in TRAIN:
        raise ValueError("training set only")
    c = motion_train(k) if start == 0 else step_train(k, start)
    flow = Motion(c["x"], local=c)
    ind = histories(c)
    fields = ["A", "B", "clean", "A1", "A2", "B1", "B2", "screen"]
    with np.load(cache / f"train_{k}_{start}.npz", allow_pickle=False) as z:
        r = {key: z[key] for key in fields}
    # Recover the unclipped screen; Sade itself has already produced the measured screen.
    pre = np.zeros_like(c["x"])
    last_mv = None
    for t, x in enumerate(c["x"]):
        mv = backward(flow, t)
        if t:
            (a, b), trust = mod.hazirla(
                x * 255.0,
                c["x"][t - 1] * 255.0,
                mv,
                last_mv,
                [r[key][t - 1] * 255.0 for key in ("A", "B")],
            )
            old = a if t % 2 == 0 else b
            fresh = r["A" if t % 2 == 0 else "B"][t]
            pre[t] = (
                x
                + r["A"][t]
                + r["B"][t]
                + (1 - trust[..., None]) * mod.PAY * (fresh - old / 255.0)
            )
        last_mv = mv
    drift = float(np.max(abs(np.clip(pre[1:], 0, 1) - r["screen"][1:])))
    if drift > 2e-6:
        raise ValueError(("preclip mismatch", drift))
    r.update(x=c["x"], pre=pre)
    d = {key: v[ind].astype("f8") * 255 for key, v in r.items()}
    d["is_a"] = ind[0] % 2 == 0
    return d


def combine(batches):
    return {key: np.concatenate([d[key] for d in batches]) for key in batches[0]}


def stats(d, role):
    b = "B" if role.startswith("B") or role == "clean_B" else "A"
    mask = d["is_a"] if b == "A" else ~d["is_a"]
    if role.endswith("held"):
        mask = ~mask
    if role.endswith("all"):
        mask = np.ones_like(mask)
    m = d["clean" if role == "clean_B" else b]
    # Time is indexed by completed appearances, not frame index or global seed.
    j = np.arange(L)
    r1, r2 = d[b + "1"], d[b + "2"]
    names = ["n", "energy", "target", "dot", "cross", "signed", "half", "lag1", "first"]
    sums = np.zeros((L, len(names)))
    for age in j:
        sel = mask[:, age]
        y = m[sel, age]

        def err(i):
            return ((y - r1[sel, i]) * (y - r2[sel, i])).sum()

        a, b2 = r1[sel, age], r2[sel, age]
        avg = (a + b2) * 0.5
        sums[age] = [
            y.size,
            (y * y).sum(),
            (a * b2).sum(),
            (y * avg).sum(),
            err(age),
            (y - avg).sum(),
            err(age // 2),
            err(max(age - 1, 0)),
            err(0),
        ]
    return sums


def read(row, fresh):
    n, energy, target, dot, cross, signed, half, lag1, first = row
    if not n:
        return {}
    q = dict(
        pixels=int(n / 3),
        gain=dot / energy if energy > 0 else None,
        rms_ratio=np.sqrt(target / energy) if target > 0 and energy > 0 else None,
        cross=cross / n,
        signed=signed / n,
    )
    if fresh:
        q.update(half=half / n, lag1=lag1 / n, first=first / n)
    return q


def by_age(data):
    global_rows = {}
    per_scene = {}
    for role in ROLENAMES:
        fresh = role.endswith("fresh") or role == "clean_B"
        all_sums = {k: stats(d, role) for k, d in data.items()}
        total = sum(all_sums.values())
        rows = []
        ranges = {}
        for j, row in enumerate(total):
            current = read(row, fresh)
            gains = [read(s[j], fresh).get("gain") for s in all_sums.values()]
            good = [v for v in gains if v is not None]
            if good:
                current.update(
                    min_k=min(good), median_k=np.median(good), max_k=max(good)
                )
            rows.append(current)
        for tag, sl in (
            ("1_3", slice(0, 3)),
            ("4_6", slice(3, 6)),
            ("7_12", slice(6, 12)),
            ("4_12", slice(3, 12)),
            ("1_12", slice(None)),
        ):
            r = read(total[sl].sum(0), fresh)
            if fresh:
                checks = [read(s[sl].sum(0), True) for s in all_sums.values()]
                r["half_wins"] = sum(int(a["half"] < a["cross"]) for a in checks)
                r["beats_lag1"] = sum(int(a["half"] < a["lag1"]) for a in checks)
            ranges[tag] = r
        global_rows[role] = dict(ages=rows, ranges=ranges)
        for k, s in all_sums.items():
            per_scene.setdefault(k, {})[role] = [read(row, fresh) for row in s]
    return global_rows, per_scene


def parts(d):
    a = d["is_a"][..., None]
    for t in (a, ~a):
        m = np.where(t, d["A"], d["B"])
        r1 = np.where(t, d["A1"], d["B1"])
        r2 = np.where(t, d["A2"], d["B2"])
        yield m, r1, r2


def fit_stats(d):
    return np.stack(
        [
            np.stack(((m * (r1 + r2) * 0.5).sum((0, 2)), (m * m).sum((0, 2))))
            for m, r1, r2 in parts(d)
        ]
    )


def score(d, gains):
    corr = d["pre"].copy()
    errors = {}
    for role, (m, r1, r2), g in zip(("fresh", "held"), parts(d), gains):
        adj = m * g[None, :, None]
        errors[role] = float(((adj - r1) * (adj - r2)).mean())
        corr += adj - m
    y = np.clip(corr, 0, 255)
    a, b = [y - (d["x"] + d["A" + i] + d["B" + i]) for i in ("1", "2")]
    errors["screen"] = float((a * b).mean())
    errors["chroma"] = float(
        ((a[..., ::2] - a[..., 1:2]) * (b[..., ::2] - b[..., 1:2])).mean()
    )
    errors["flick"] = float(
        (np.diff(a, n=2, axis=1) * np.diff(b, n=2, axis=1)).mean() / 16
    )
    return errors


def validation(data):
    folds = {}
    moments = {k: fit_stats(d) for k, d in data.items()}
    for k, d in data.items():
        t = sum(v for i, v in moments.items() if i != k)
        const = t[:, 0].sum(1) / t[:, 1].sum(1)
        age = t[:, 0] / t[:, 1]
        folds[k] = {
            "identity": score(d, np.ones_like(age)),
            "constant": score(d, np.repeat(const[:, None], L, axis=1)),
            "age": score(d, age),
            "surfaces": len(d["x"]),
        }
    keys = ("fresh", "held", "screen", "chroma", "flick")
    wins = {
        k: sum(
            int(r["age"][k] < min(r["identity"][k], r["constant"][k]))
            for r in folds.values()
        )
        for k in keys
    }
    pooled = {
        a: {
            k: sum(r[a][k] * r["surfaces"] for r in folds.values())
            / sum(r["surfaces"] for r in folds.values())
            for k in keys
        }
        for a in ("identity", "constant", "age")
    }
    passes = dict(
        both_roles=min(wins["fresh"], wins["held"]) >= 6,
        screen=pooled["age"]["screen"]
        < min(pooled["identity"]["screen"], pooled["constant"]["screen"]),
        colour=pooled["age"]["chroma"] <= pooled["identity"]["chroma"],
        flicker=pooled["age"]["flick"] <= pooled["identity"]["flick"],
    )
    result = dict(
        folds=folds,
        pooled=pooled,
        wins_vs_both=wins,
        checks=passes,
        freeze=all(passes.values()),
    )
    if result["freeze"]:
        total = sum(moments.values())
        result["gains"] = (total[:, 0] / total[:, 1]).tolist()
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    mod = external(args.source)
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    decision = {"train": list(TRAIN), "sha256_sade": SHA, "ages": list(range(1, 13))}
    for group, starts in (("motion", [0]), ("step", [3, 4])):
        d = {
            k: combine([cohort(mod, args.cache, k, start) for start in starts])
            for k in TRAIN
        }
        summary, rows = by_age(d)
        decision[group + "_counts"] = {k: len(v["x"]) for k, v in d.items()}
        if group == "motion":
            decision["validation"] = validation(d)
        to_json(out / ("age_" + group + ".json"), summary)
        to_json(out / ("age_" + group + "_scenes.json"), rows)
        del d
    to_json(out / "age_decision.json", decision)


if __name__ == "__main__":
    main()
