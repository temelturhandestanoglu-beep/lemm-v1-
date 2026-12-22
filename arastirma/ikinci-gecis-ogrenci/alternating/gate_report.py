"""Aggregate unrounded sufficient statistics, never pool groups across resolutions."""

import json
from collections import defaultdict
from pathlib import Path
import numpy as np
from .gate_score import BASE, OFFSETS
from .gate_run import arguments
from .shared_inputs import ORIGINAL, REV
from .scenes import TEST, PAIRED
from .input_gate import K
from .metrics_roi import db


def pack(v):
    if isinstance(v, dict):
        return {k: pack(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [pack(x) for x in v]
    return round(float(v), 7) if isinstance(v, (float, np.floating)) else v


def collect(records):
    sums = defaultdict(lambda: defaultdict(lambda: [0.0, 0]))
    for d in records:
        for key, stats in d["stats"].items():
            for metric, (v, n) in stats.items():
                pair = sums[key][metric]
                pair[0] += v
                pair[1] += n
    methods = {}
    for key, s in sums.items():
        row = {k: a / n for k, (a, n) in s.items()}
        row["cross_dB"] = db(row["screen"])
        row["samples"] = {
            k: int(v[1] // 3)
            for k, v in s.items()
            if k
            in (
                "screen",
                "new",
                "recent",
                "fast",
                "exposed",
                "A",
                "B",
                "mix",
                "B_new",
                "odd_A_new",
                "seam",
                "spot",
                "next_even",
                "trail",
            )
        }
        methods[key] = row
    return methods


def score_group(records, mates=()):
    seq = {s: collect([d]) for s, d in records.items()}
    pooled = collect(list(records.values()) + list(mates))
    wins = {}
    for name in BASE[:-1]:
        wins[name] = {
            k: sum(
                int((r["raw"][k] - r[name][k]) * sign > 0)
                for r in seq.values()
                if k in r[name]
            )
            for k, sign in [("frame_dB", 1), ("screen", -1), ("new", -1)]
        }

    def superior(r, metric, sign):
        return all(
            (r["raw"][metric] - r[name][metric]) * sign > 0 for name in BASE[:-1]
        )

    all5 = {
        k: [s for s, r in seq.items() if k in r["raw"] and superior(r, k, sign)]
        for k, sign in [("frame_dB", 1), ("screen", -1), ("new", -1)]
    }
    frames = sum(len(d["frames"]["raw"]) for d in records.values())
    return dict(
        clips=list(records),
        frames=frames,
        gate_fraction=float(np.mean([d["new_share"] for d in records.values()])),
        remap_fraction=float(np.mean([d["remap_share"] for d in records.values()])),
        seed_mse=float(np.mean([d["seed_mse"] for d in records.values()])),
        raw_wins=wins,
        raw_beats_all=all5,
        methods=pooled,
    )


def published(root, shared):
    source = json.loads((root / "sonuclar/ham_birlestirme.json").read_text())
    by = defaultdict(dict)
    for row in source:
        name = row["kume"] + "_" + row["kaynak"]
        t = row["kare"]
        assert t in range(3, 10) and t not in by[name]
        by[name][t] = row
    assert len(by) == 10 and all(len(v) == 7 for v in by.values())

    def average(names):
        return {
            k: float(np.mean([r[label] for name in names for r in by[name].values()]))
            for k, label in [
                ("one", "psnr_gercek1"),
                ("double", "psnr_iki_kat"),
                ("raw", "psnr_ham_birlestirme"),
            ]
        }

    deltas = {
        s: {
            k: max(abs(a - by[s][i + 3]["degisen_alan"]) for i, a in enumerate(row[k]))
            for k in ("new_share", "remap_share")
        }
        for s, row in shared.items()
    }
    return dict(
        source=REV,
        all10=average(by),
        verified=average(shared),
        first6=average([s for s in by if s[3:] in ORIGINAL]),
        each={s: average([s]) for s in by},
        max_share_gap=deltas,
    )


def to_json(path, obj):
    path.write_text(
        json.dumps(pack(obj), allow_nan=False, indent=1, ensure_ascii=False) + "\n"
    )


def main():
    p = arguments()
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()

    def read(keys):
        return {
            s: json.loads((args.root / "stats" / (s + ".json")).read_text())
            for s in keys
        }

    shared = read([k + "_" + n for k in ["S0", "S1"] for n in args.names])
    six = {s: v for s, v in shared.items() if s[3:] in ORIGINAL}
    local = read(["test_" + str(i) for i in TEST])
    mates = read(["paired_" + str(i) for i in PAIRED])
    checks = published(args.cla, shared)
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    overview = dict(
        k=K,
        offsets=OFFSETS,
        published=checks,
        shared=score_group(shared),
        local=score_group(local, mates.values()),
    )
    if len(six) == 6 and len(shared) != 6:
        overview["first6"] = score_group(six)
    for key, sets in (("shared", shared), ("local", local)):
        details = {}
        frames = {}
        for name, v in sets.items():
            group = collect([v])
            assert set(BASE) <= group.keys()
            details[name] = {
                a: {
                    k: stats.get(k)
                    for k in (
                        "frame_dB",
                        "screen",
                        "new",
                        "odd",
                        "even",
                        "seam",
                        "spot",
                        "chroma_new",
                        "flick_recent",
                    )
                }
                for a, stats in group.items()
            }
            frames[name] = {k: v["frames"][k] for k in BASE}
            assert all(len(scores) == 7 for scores in frames[name].values())
        to_json(out / ("gate_" + key + ".json"), details)
        to_json(
            out / ("frames_" + key + ".json"),
            dict(columns=["PSNR_R0_dB", "cross_R1_R2"], first=3, results=frames),
        )
    to_json(out / "gate_summary.json", overview)


if __name__ == "__main__":
    main()
