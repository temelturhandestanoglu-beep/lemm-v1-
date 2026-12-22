"""Read-only, single pass scoring of one frozen screen and two fixed controls.

Only the local clips have a true fast-light label. Geometric disocclusions
come from the same independent layers used by the previous Sade comparison.
Gate summaries are diagnostics only. Predictions never determine score support.
"""

import json
from pathlib import Path
import time
import numpy as np
import torch

from .gate_reveal import layers
from .gate_run import arguments, inputs
from .gate_score import OFFSETS, acc, colour, cross, measure, refs, regions
from .input_gate import combine
from .sade_eval import add_ranges, age_scores, geometric_age, summary
from .scenes import PAIRED, WARM


def load_candidate(args, name, shape):
    path = args.candidate / (name + ".npz")
    deadline = time.monotonic() + args.wait
    while not path.is_file():
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise FileNotFoundError(path)
        time.sleep(min(remaining, 0.5))
    with np.load(path, allow_pickle=False) as z:
        screen = z["screen"]
        gates = {}
        for key in ("light", "reveal"):
            a = z[key]
            if a.shape == shape[:-1] + (1,):
                a = a[..., 0]
            if (
                a.shape != shape[:-1]
                or not np.isfinite(a).all()
                or a.min() < 0
                or a.max() > 1
            ):
                raise ValueError(f"{name}: invalid {key} scores")
            gates[key] = a
    return screen, gates


def screens(args, name, flow, candidate):
    with np.load(args.root / "gates" / f"{name}_h0.npz", allow_pickle=False) as z:
        yield "raw", combine(flow, z["-1"], -1, False)[0]
    with np.load(args.cache / (name + ".npz"), allow_pickle=False) as z:
        yield "sade", z["screen"]
    yield "candidate", candidate


def gate_stats(flow, age, maps):
    masks = {"all": None, "new": flow.events, "exposed": age == 1}
    if flow.local is not None:
        masks["fast"] = flow.local["fast"]
        if np.any(masks["fast"] & masks["exposed"]):
            raise ValueError("lighting and fresh reveal labels overlap")
    totals = {}
    for label, mask in masks.items():
        values = {}
        for key, a in maps.items():
            v = a[WARM:] if mask is None else a[WARM:][mask[WARM:]]
            acc(values, key + "_mean", v.sum(dtype=np.float64), v.size)
            acc(values, key + "_ge_05", np.count_nonzero(v >= 0.5), v.size)
        if values:
            totals[label] = values
    return totals


def event_scores(d, flow, age, y, ref):
    # Restrict the full flicker operator to the current event. Its two previous
    # samples can straddle a change, unlike the stable-age 3..6 diagnostics.
    def residual(t):
        return tuple((y[t] - r[t]) * 255 for _, r in ref[1:])

    prev = residual(WARM - 1)
    prev2 = tuple(flow.move(v, WARM - 1) for v in residual(WARM - 2))
    for t in range(WARM, len(y)):
        e = residual(t)
        wp = tuple(flow.move(v, t) for v in prev)
        flick = tuple(
            (a - 2 * b + flow.move(c, t)) * 0.25 for a, b, c in zip(e, wp, prev2)
        )
        prev, prev2 = e, wp
        cross(d, "flick_exposed", flick, age[t] == 1)
        if flow.local is not None:
            light = flow.local["fast"][t]
            # measure() already provides the RGB cross error under "fast".
            colour(d, "_fast", e, light)
            cross(d, "flick_fast", flick, light)
    if "age1" in d:
        d["exposed"] = d["age1"]
        d["chroma_exposed"] = d["chroma_age1"]


def evaluate(args):
    masks = {} if args.local_only else {k: fg for k, _, fg in layers(args)}
    trials, records, gate_records = {}, {}, {}
    for name, flow, _ in inputs(args):
        candidate, gates = load_candidate(args, name, flow.x.shape)
        start = time.monotonic()
        split, key = name.split("_", 1)
        replay = split == "paired"
        paired = split in ("test", "paired") and int(key) in PAIRED
        if replay:
            q, rgb, cohort, memory = trials.pop(key)
            if flow.local["fg"].any() or not np.array_equal(rgb, flow.x[q]):
                raise ValueError("paired RGB mismatch: " + name)
            stats = records["test_" + key]
        else:
            fg = masks.pop(name) if flow.local is None else flow.local["fg"]
            age = geometric_age(flow, fg)
            reg = regions(flow)
            gate_records[name] = gate_stats(flow, age, gates)
            stats = records[name] = {}
            if paired:
                q = age > 0
                memory = {}
                trials[key] = (q, flow.x[q], age[q], memory)
        ref = list(refs(args, name))
        for tag, y in screens(args, name, flow, candidate):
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
                    diff = memory.pop(tag) - err
                    for j in range(1, 7):
                        cross(stats[tag], f"trail_age{j}", diff, cohort == j)
                    continue
                memory[tag] = err
            d, _ = measure(flow, y, None, ref, reg)
            age_scores(d, flow, age, y, ref)
            event_scores(d, flow, age, y, ref)
            stats[tag] = d
        if replay and memory:
            raise ValueError("incomplete replay: " + name)
        print(name, round(time.monotonic() - start, 2), flush=True)
    if trials or masks:
        raise ValueError("unmatched clips")
    for stats in records.values():
        for d in stats.values():
            add_ranges(d)
            if "trail_age1" in d:
                d["trail"] = d["trail_age1"]
    return records, gate_records


def aggregate(records, gate_records, names):
    group = summary(records, names)
    samples = {}
    totals = {}
    for name in names:
        # Record support even for the two-channel chroma and scalar bias metrics.
        d = records[name]["candidate"]
        sizes = {k: n for k, (_, n) in d.items()}
        for values in records[name].values():
            if {k: n for k, (_, n) in values.items()} != sizes:
                raise ValueError("different method supports: " + name)
        for k, n in sizes.items():
            if k != "frame_dB":
                channels = (
                    1 if k.startswith("bias") else 2 if k.startswith("chroma") else 3
                )
                samples[k] = samples.get(k, 0) + n // channels
        for mask, stats in gate_records[name].items():
            for k, (value, n) in stats.items():
                acc(totals.setdefault(mask, {}), k, value, n)
    group["samples"] = samples
    group["gates"] = {}
    for mask, stats in totals.items():
        n = samples["screen" if mask == "all" else mask]
        if any(count != n for _, count in stats.values()):
            raise ValueError("gate support mismatch: " + mask)
        group["gates"][mask] = dict(
            pixels=n, **{k: v / n for k, (v, _) in stats.items()}
        )
    return group


def to_json(path, obj):
    # Keep full precision for strict no-regression comparisons.
    path.write_text(json.dumps(obj, allow_nan=False, indent=1) + "\n")


def main():
    p = arguments()
    for key in ("sources", "cache", "candidate", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument(
        "--wait",
        type=int,
        nargs="?",
        const=900,
        default=0,
        help="seconds per missing candidate file; publish with atomic rename",
    )
    args = p.parse_args()
    if args.wait < 0 or args.local_only and args.shared_only:
        p.error("invalid wait duration or conflicting groups")
    torch.set_num_threads(1)
    records, gates = evaluate(args)
    groups = {"reference_offsets": list(OFFSETS)}
    for label, prefix in (
        ("shared", "S"),
        ("local", "test_"),
        ("test_27", "test_27"),
        ("S1_satranc", "S1_satranc"),
    ):
        names = [k for k in records if k.startswith(prefix)]
        if names:
            groups[label] = aggregate(records, gates, names)
    args.out.mkdir(exist_ok=True, parents=True)
    to_json(args.out / "color_summary.json", groups)
    to_json(
        args.out / "color_clips.json",
        {k: aggregate(records, gates, [k]) for k in records},
    )


if __name__ == "__main__":
    main()
