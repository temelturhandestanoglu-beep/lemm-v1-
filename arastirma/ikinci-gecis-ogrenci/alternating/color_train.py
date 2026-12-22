"""Compare a fixed 4x3 screen grid on training data only; no neural fit."""

from pathlib import Path
import argparse, itertools, json, time
from collections import defaultdict
import numpy as np
from .sade_renk import RULES, MODES, components, render
from .sade_run import external, backward, SHA
from .scenes import TRAIN, scene, WARM
from .input_gate import Motion
from .gate_score import cross, colour, acc
from .sade_eval import geometric_age


def grid(mod, c, f, z):
    result = {
        r + "_" + m: np.empty_like(c["x"]) for r, m in itertools.product(RULES, MODES)
    }
    result["raw"] = z["raw"]
    result["sade"] = z["screen"]
    for key in result:
        if key not in ("raw", "sade"):
            result[key][0] = z["screen"][0]
    slots = [z["A"][0] * 255, z["B"][0] * 255]
    prev_mv = backward(f, 0)
    for t in range(1, len(f.x)):
        x = f.x[t] * 255
        prev = f.x[t - 1] * 255
        mv = backward(f, t)
        prepared, T = mod.hazirla(x, prev, mv, prev_mv, slots)
        j = t % 2
        fresh = z[("A", "B")[j]][t] * 255
        args = components(x, prev, mv, prev_mv, slots, prepared, T, fresh, j)
        for rule, mode in itertools.product(RULES, MODES):
            result[rule + "_" + mode][t] = render(args, rule, mode) / 255.0
        slots = [z["A"][t] * 255, z["B"][t] * 255]
        prev_mv = mv
    # Cached signed slots were normalized by 255. Rounding is limited to float precision.
    drift = float(np.max(abs(result["a_fill"] - result["sade"])))
    if drift > 2e-6:
        raise ValueError(("baseline reprojection", drift))
    return result, drift


def evaluate_one(mod, root, k):
    if k not in TRAIN:
        raise ValueError("private training indices only")
    stats = defaultdict(dict)
    stored = {}
    max_drift = 0.0
    for empty in (0, 1):
        c = scene(k, empty=bool(empty))
        f = Motion(c["x"], local=c)
        with np.load(root / f"{k}_{empty}.npz", allow_pickle=False) as cache:
            z = {a: cache[a] for a in cache.files}
        screens, delta = grid(mod, c, f, z)
        max_drift = max(max_drift, delta)
        if not empty:
            age = geometric_age(f, c["fg"])
            q = age > 0
            pixels = f.x[q]
        elif not np.array_equal(pixels, f.x[q]):
            raise ValueError("mismatched replay")
        for name, y in screens.items():
            d = stats[name]
            e1, e2 = [(y - z[key]) * 255 for key in ("r1", "r2")]
            data = np.stack([e1[q], e2[q]])
            if empty:
                residual = stored[name] - data
                cross(d, "trail", residual, age[q] == 1)
                cross(d, "trail_age1_6", residual)
                continue
            stored[name] = data
            for t in range(WARM, len(y)):
                e = (e1[t], e2[t])
                cross(d, "screen", e)
                colour(d, "", e)
                for key, mask in [
                    ("new", f.events[t]),
                    ("fast", c["fast"][t]),
                    ("exposed", c["exposed"][t]),
                ]:
                    cross(d, key, e, mask)
                    colour(d, "_" + key, e, mask)
                f2 = tuple(
                    (
                        v[t]
                        - 2 * f.move(v[t - 1], t)
                        + f.move(f.move(v[t - 2], t - 1), t)
                    )
                    * 0.25
                    for v in (e1, e2)
                )
                cross(d, "flick", f2)
                cross(d, "flick_recent", f2, c["age"][t] > 0)
        del screens, z
    return dict(sums=stats, drift=max_drift)


def pool(logs):
    stats = defaultdict(dict)
    for record in logs:
        for method, fields in record["sums"].items():
            for key, (v, n) in fields.items():
                acc(stats[method], key, v, n)
    return {
        method: {
            key: v / n for key, (v, n) in fields.items() if not key.startswith("bias")
        }
        for method, fields in stats.items()
    }


LIMITS = {
    "screen": "sade",
    "chroma": "raw",
    "flick": "sade",
    "trail": "sade",
    "trail_age1_6": "sade",
}


def decide(m):
    candidates = []
    verdict = {}
    for rule, mode in itertools.product(RULES, ("keep", "scale")):
        k = rule + "_" + mode
        ratios = {j: m[k][j] / m[ref][j] for j, ref in LIMITS.items()}
        if not all(m[ref][j] > 0 for j, ref in LIMITS.items()):
            raise ValueError("nonpositive control")
        miss = max(0, max(ratios.values()) - 1)
        verdict[k] = dict(ratios=ratios, pass_training=not miss)
        candidates.append((miss, m[k]["chroma"], m[k]["chroma_new"], m[k]["screen"], k))
    best = min(candidates)[-1]
    return best, verdict


def main():
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--wait", type=float, default=0)
    args = p.parse_args()
    mod = external(args.source)
    logs = {}
    for k in TRAIN:
        ts = time.time()
        while not all((args.root / f"{k}_{e}.npz").is_file() for e in (0, 1)):
            if time.time() - ts >= args.wait:
                raise FileNotFoundError(k)
            time.sleep(1)
        logs[k] = evaluate_one(mod, args.root, k)
        print(k, round(time.time() - ts, 2), flush=True)
    m = pool(logs.values())
    selected, checks = decide(m)
    data = dict(
        sade_sha=SHA,
        train=list(TRAIN),
        methods=m,
        selected=selected,
        checks=checks,
        max_replay_drift=max(v["drift"] for v in logs.values()),
        by_scene={k: pool([log]) for k, log in logs.items()},
    )
    args.out.write_text(json.dumps(data, allow_nan=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
