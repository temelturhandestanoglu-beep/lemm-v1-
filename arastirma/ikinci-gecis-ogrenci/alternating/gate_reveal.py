"""Recover ground-truth foreground masks from the pinned sequence generator.
These masks are used exclusively in a diagnostic, never in the live gate or NR history.
"""

import json, importlib.util, hashlib
from pathlib import Path
from collections import defaultdict
import numpy as np
import torch
from .gate_run import arguments
from .gate_score import refs, runs, cross, acc
from .input_gate import Motion
from .gate_report import to_json
from .scenes import WARM


def layers(args):
    spec = importlib.util.spec_from_file_location(
        "diziler", args.cla / "sinav/diziler.py"
    )
    d = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(d)
    sources = {n: d.oku(args.sources, n) for n in d.SIRA}
    checks = json.loads((args.cla / "sinav/karma.json").read_text())
    for k in ("S0", "S1"):
        rng = np.random.default_rng(900 + int(k[1:]))
        for i, n in enumerate(d.SIRA):
            a, b = sources[n], sources[d.SIRA[(i + 1) % 5]]
            if a is None:
                continue
            r = d.dizi(a, rng, a if b is None else b)
            if n not in args.names:
                continue
            x, m, h = [np.stack(z) for z in zip(*r)]
            m = m.astype("f2")
            for part, v in (("x", x), ("mv", m)):
                if hashlib.sha256(v.tobytes()).hexdigest() != checks[k][n][part]:
                    raise ValueError(k + n)
            yield k + "_" + n, Motion(x.astype("f") / 255, m.astype("f")), h < 0.5


def labels(f, fg):
    age = np.zeros(fg.shape, "u1")
    for t in range(1, len(fg)):
        # Require all appreciable taps to agree. Avoid counting off-screen
        # pixels and partial coverage as freshly uncovered opaque surface.
        a = f.move(fg[t - 1, ..., None].astype("f"), t)[..., 0] > 0.999
        age[t][~fg[t] & a] = 1
        for j in (1, 2):
            old = f.move((age[t - 1] == j)[..., None].astype("f"), t)[..., 0] > 0.999
            age[t][~fg[t] & old] = j + 1
    return age


def edges(d, f, y, ref, age):
    for t in range(WARM, len(y)):
        q = age[t] == 1
        e = tuple((y[t] - b[t]) * 255 for _, b in ref[1:])
        for j in (1, 2, 3):
            cross(d, "age" + str(j), e, age[t] == j)
        if not q.any():
            continue
        cross(d, "odd" if t % 2 else "even", e, q)
        cross(d, "caught", e, q & f.events[t])
        cross(d, "missed", e, q & ~f.events[t])
        # Signed projection on the previous-to-current colour difference.
        # A positive value points back towards the old object. Controls compare
        # to both two-pass runs, so NR's own lag is not treated as a target of zero.
        u = (f.move(f.x[t - 1], t)[q] - f.x[t][q]) * 255
        norm = np.linalg.norm(u, axis=-1)
        strong = norm > np.sqrt(3) * 10
        if strong.any():
            unit = u[strong] / norm[strong, None]
            z = [np.sum(a[q][strong] * unit, -1) / np.sqrt(3.0) for a in e]
            acc(d, "towards_old", np.sum((z[0] + z[1]) * 0.5, dtype="f8"), len(z[0]))
            cross(d, "axis", z)


def main():
    p = arguments()
    p.add_argument("--sources", type=Path, required=True)
    p.add_argument("--ready", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    torch.set_num_threads(1)
    results = args.root / "reveal"
    results.mkdir(exist_ok=True)
    ids = [s + "_" + n for s in ("S0", "S1") for n in args.names]
    for name, f, fg in layers(args):
        dst = results / (name + ".json")
        if dst.exists():
            continue
        if args.ready and not (args.root / "stats" / dst.name).is_file():
            continue
        age = labels(f, fg)
        count = int(np.sum(age[WARM:] == 1))
        caught = int(np.sum((age[WARM:] == 1) & f.events[WARM:]))
        stats = defaultdict(dict)
        if count:
            ref = list(refs(args, name))
            for tag, y, meta in runs(args, name, f, ref[0][0]):
                edges(stats[tag], f, y, ref, age)
        dst.write_text(
            json.dumps(dict(count=count, caught=caught, stats=stats), allow_nan=False)
        )
        print(name, count, caught, flush=True)
    if not all((results / (s + ".json")).exists() for s in ids):
        return
    sums = defaultdict(lambda: defaultdict(lambda: [0.0, 0]))
    amounts = {}
    for s in ids:
        v = json.loads((results / (s + ".json")).read_text())
        amounts[s] = [v["count"], v["caught"]]
        for k, fields in v["stats"].items():
            for j, (a, n) in fields.items():
                sums[k][j][0] += a
                sums[k][j][1] += n
    methods = {
        k: {j: a / n for j, (a, n) in fields.items()} for k, fields in sums.items()
    }
    to_json(
        args.out,
        dict(
            clips_total_detected=amounts,
            age123_counts=[
                int(sums["raw"]["age" + str(j)][1] // 3) for j in range(1, 4)
            ],
            methods=methods,
        ),
    )


if __name__ == "__main__":
    main()
