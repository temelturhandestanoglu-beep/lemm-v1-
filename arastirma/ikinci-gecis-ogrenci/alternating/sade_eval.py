"""One-pass, offline comparison of frozen screens. Does not invoke or fit a network.

All images use normalized RGB. The same two offset references, event masks,
geometric ages and temporal operator are used for every screen. Only aggregate
scalars are exported. Absent metrics mean no eligible pixels, never zero error.
"""

from pathlib import Path
import time

import numpy as np
import torch

from baselines import extrapolate
from gain import adaptive
from .gate_report import to_json
from .gate_reveal import layers
from .gate_run import arguments, inputs
from .gate_score import GAIN, OFFSETS, acc, cross, measure, refs, regions
from .input_gate import combine
from .metrics_roi import db
from .scenes import PAIRED, WARM


def geometric_age(flow, foreground):
    """Follow uncovered background only. Illumination changes do not reset age."""
    age = np.zeros_like(foreground, dtype="u1")
    for t in range(1, len(age)):
        background = ~foreground[t]
        if flow.local is None:
            # Extend gate_reveal.labels to six frames. Never interpolate age
            # values themselves: taps from different cohorts cannot be mixed.
            for j in range(6):
                source = foreground[t - 1] if not j else age[t - 1] == j
                valid = flow.move(source[..., None].astype("f"), t)[..., 0] > 0.999
                age[t, background & valid] = j + 1
        elif t >= WARM:
            # Local scenes have exact integer motion and a toroidal canvas.
            prev = flow.move(age[t - 1, ..., None], t)[..., 0]
            visible = background & (prev > 0) & (prev < 6)
            age[t, visible] = prev[visible] + 1
            age[t, flow.local["exposed"][t]] = 1
    if flow.local is not None and not np.array_equal(age == 1, flow.local["exposed"]):
        raise ValueError("geometric exposure mismatch")
    return age


def screens(args, name, flow, first):
    with np.load(args.root / "gates" / f"{name}_h0.npz", allow_pickle=False) as z:
        for method, w in (("raw", -1), ("type4", 4)):
            yield method, combine(flow, z[str(w)], w, w == 4)[0]
    yield "extrap", np.stack([extrapolate(x, p) for x, p in zip(flow.x, first)])
    yield "gain57", np.stack([adaptive(x, p, GAIN) for x, p in zip(flow.x, first)])
    for method, path in (("sade", args.cache), ("adjusted", args.adjusted_cache)):
        if path is None:
            continue
        with np.load(path / f"{name}.npz", allow_pickle=False) as z:
            yield method, z["screen"]


def age_scores(d, flow, age, screen, ref):
    """Measure colour and flicker on exactly the same support as RGB."""

    def residual(t):
        return tuple((screen[t] - r[t]) * 255 for _, r in ref[1:])

    prev = residual(WARM - 1)
    prev2 = tuple(flow.move(v, WARM - 1) for v in residual(WARM - 2))
    for t in range(WARM, len(age)):
        e = residual(t)
        wp = tuple(flow.move(v, t) for v in prev)
        flick = tuple(
            (a - 2 * b + flow.move(c, t)) * 0.25 for a, b, c in zip(e, wp, prev2)
        )
        prev, prev2 = e, wp
        if not age[t].any():
            continue
        # Before age three the temporal stencil crosses the reveal itself.
        for j in range(1, 7):
            mask = age[t] == j
            if not mask.any():
                continue
            key = f"age{j}"
            a, b = (v[mask] for v in e)
            cross(d, key, (a, b))
            cross(d, "chroma_" + key, tuple(v[:, ::2] - v[:, 1:2] for v in (a, b)))
            if j >= 3:
                cross(d, "flick_" + key, flick, mask)


def add_ranges(d):
    for prefix in ("", "chroma_", "flick_", "trail_"):
        for start in (1, 4):
            if start == 1 and prefix == "flick_":
                continue
            for j in range(start, 7):
                val, n = d.get(f"{prefix}age{j}", (0, 0))
                acc(d, f"{prefix}age{start}_6", val, n)


def evaluate(args):
    # layers() replays the pinned generator and verifies both image and motion
    # digests. Only binary foreground labels are retained. inputs() separately
    # checks the actual scored NPZs against those same digests.
    masks = {} if args.local_only else {k: fg for k, _, fg in layers(args)}
    trial = {}
    records = {}
    for name, flow, _ in inputs(args):
        start = time.monotonic()
        split, i = name.split("_", 1)
        replay = split == "paired"
        paired = split in ("paired", "test") and int(i) in PAIRED
        if replay:
            original = "test_" + i
            q, x, age, memory = trial.pop(i)
            if flow.local["fg"].any() or not np.array_equal(x, flow.x[q]):
                raise ValueError("mismatched exposed RGB in " + name)
            stats = records[original]
        else:
            fg = flow.local["fg"] if flow.local is not None else masks.pop(name)
            age = geometric_age(flow, fg)
            reg = regions(flow)
            stats = records[name] = {}
            if paired:
                q = age > 0
                memory = {}
                trial[i] = (q, flow.x[q], age, memory)
        ref = list(refs(args, name))
        for tag, y in screens(args, name, flow, ref[0][0]):
            if (
                y.shape != flow.x.shape
                or not np.isfinite(y).all()
                or y.min() < 0
                or y.max() > 1
            ):
                raise ValueError(f"{name}/{tag}: invalid screen")
            if paired:
                err = np.stack([(y[q] - r[q]) * 255 for _, r in ref[1:]])
                if replay:
                    delta = memory.pop(tag) - err
                    cohort = age[q]
                    for j in range(1, 7):
                        cross(stats[tag], f"trail_age{j}", delta, cohort == j)
                    continue
                memory[tag] = err
            d, _ = measure(flow, y, None, ref, reg)
            age_scores(d, flow, age, y, ref)
            stats[tag] = d
        if replay and memory:
            raise ValueError("incomplete matched replay")
        print(name, round(time.monotonic() - start, 2), flush=True)
    if trial or masks:
        raise ValueError("unmatched clips")
    for methods in records.values():
        for d in methods.values():
            add_ranges(d)
            if "trail_age1" in d:
                d["trail"] = d["trail_age1"]
    return records


def summary(records, names):
    """Pool signed sums over pixels, not the means of unequal groups."""
    methods = {}
    counts = None
    for method in records[names[0]]:
        d = {}
        for name in names:
            for key, (value, n) in records[name][method].items():
                acc(d, key, value, n)
        current = {}
        for key, (_, n) in d.items():
            if key == "frame_dB" or key.startswith("bias"):
                continue
            if not key.startswith(("chroma", "flick_", "trail_")):
                current[key] = n // 3
            elif key in (
                "flick_recent",
                "flick_stable",
                "trail_age4_6",
                "trail_age1_6",
            ):
                current[key] = n // 3
        if counts is not None and counts != current:
            raise ValueError("different support between methods")
        counts = current
        row = {k: v / n for k, (v, n) in d.items()}
        row["cross_dB"] = db(row["screen"])
        methods[method] = row
    return dict(
        clips=names, frames=int(d["frame_dB"][1]), samples=counts, methods=methods
    )


def main():
    p = arguments()
    p.add_argument("--sources", type=Path, required=True)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--adjusted-cache", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.local_only and args.shared_only:
        p.error("choose at most one subset")
    torch.set_num_threads(1)
    records = evaluate(args)
    groups = {"reference_offsets": list(OFFSETS)}
    for label, prefix in (
        ("shared", "S"),
        ("s0", "S0_"),
        ("local", "test_"),
        ("test_27", "test_27"),
    ):
        names = [k for k in records if k.startswith(prefix)]
        if names:
            groups[label] = summary(records, names)
    args.out.mkdir(exist_ok=True, parents=True)
    to_json(args.out / "sade_summary.json", groups)
    to_json(args.out / "sade_clips.json", {k: summary(records, [k]) for k in records})


if __name__ == "__main__":
    main()
