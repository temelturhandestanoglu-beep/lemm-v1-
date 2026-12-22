"""Follow an odd-frame event to the next healthy B. No new NR calls."""

from collections import defaultdict
from pathlib import Path
import json
import numpy as np
import torch
from .gate_run import inputs, arguments
from .gate_score import refs, cross, acc
from .input_gate import combine, WIDTHS, gate
from .gate_report import to_json
from .scenes import WARM


def cohorts(f):
    out = []
    for t in range(WARM + 2, len(f.x), 2):
        # Require an event in t-2 and two consecutive stable steps.
        v = f.move(f.events[t - 2, ..., None].astype("f"), t - 1)
        v = v * (~f.events[t - 1])[..., None]
        v = f.move(v, t)[..., 0]
        valid = (v > 0.999) & ~f.events[t]
        # Same clean B subset for all widths. The 8 px gate is the widest.
        strict = valid & (gate(f.events[t], max(WIDTHS)) == 1)
        out.append((t, valid, strict))
    return out


def boundary(d, f, screen, pairs):
    for t in range(WARM, len(f.x), 2):
        residual = [(screen[t] - b[t]) * 255 for a, b in pairs]
        for ax in (0, 1):
            sides = np.diff(f.events[t], axis=ax)
            if not sides.any():
                continue
            a, b = [np.diff(r, axis=ax)[sides] for r in residual]
            # Conservative count. Threshold the signed cross product, not each RGB error.
            strong = np.mean(a.astype("f8") * b, -1) > 25
            acc(d, "edge_cross_over25", strong.sum(), strong.size)


def diagnose(args, name, f):
    pairs = list(refs(args, name))[1:]
    masks = cohorts(f)
    d = defaultdict(dict)
    for h in (0, 1):
        with np.load(args.root / "gates" / f"{name}_h{h}.npz") as z:
            for w in (-1, *WIDTHS):
                m = z[str(w)]
                for typed in range(1 if w < 0 else 2):
                    key = (
                        "raw" if w < 0 else ("type" if typed else "input") + str(w)
                    ) + ("_H" if h else "")
                    screen, other, beta = combine(f, m, w, typed)
                    boundary(d[key], f, screen, pairs)
                    for t, valid, strict in masks:
                        e = [(screen[t] - b[t]) * 255 for a, b in pairs]
                        cross(d[key], "follow_screen", e, valid)
                        cross(d[key], "follow_pure_screen", e, strict)
                        # Actual individual B target uses the full P2-P1.
                        assert (beta[t][strict] == 1).all()
                        cross(
                            d[key],
                            "follow_pure_B",
                            [(m[t] - (b[t] - a[t])) * 255 for a, b in pairs],
                            strict,
                        )
    return d


def main():
    p = arguments()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--ready", action="store_true")
    args = p.parse_args()
    torch.set_num_threads(1)
    cache = args.root / "follow"
    cache.mkdir(exist_ok=True)
    grouped = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0.0, 0])))
    done = True
    for name, f, _ in inputs(args):
        if name.startswith("paired_"):
            continue
        path = cache / (name + ".json")
        if not path.exists():
            if args.ready and not (args.root / "stats" / path.name).exists():
                done = False
                continue
            stats = diagnose(args, name, f)
            path.write_text(json.dumps(stats, allow_nan=False))
            print(name, flush=True)
        tag = "shared" if name.startswith("S") else "local"
        for k, vals in json.loads(path.read_text()).items():
            for key, (v, n) in vals.items():
                pair = grouped[tag][k][key]
                pair[0] += v
                pair[1] += n
    if done:
        out = {}
        for tag, group in grouped.items():
            count = {
                k: n // (1 if k.startswith("edge") else 3)
                for k, (v, n) in group["raw"].items()
            }
            out[tag] = dict(
                samples=count,
                methods={
                    k: {j: v / n for j, (v, n) in row.items()}
                    for k, row in group.items()
                },
            )
        to_json(args.out, out)


if __name__ == "__main__":
    main()
