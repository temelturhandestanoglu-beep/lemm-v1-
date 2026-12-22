"""Aggregate only like-sized observations. Keep both independent panels separate."""

import argparse
import json
import math
from pathlib import Path
from student import load
from score import mean_rows


def pool(rows):
    # All cases in the same panel have equal pixel counts. Mean image PSNR
    # and PSNR from pooled MSE answer different questions.
    out = {}
    for key, q in mean_rows(list(rows.values())).items():
        mse = q["mse"]
        out[key] = {
            metric: q[metric]
            for metric in (
                "mae",
                "fraction_gt2",
                "p95",
                "grad_mae",
                "rgb_bias_abs",
                "extra_clipping",
            )
        }
        out[key].update(
            pooled_psnr_db=10 * math.log10(255**2 / mse),
            mean_image_psnr_db=q["psnr_db"],
            frame_mean_share=q["mse_frame_mean"] / mse,
            tile16_mean_share=q["mse_16_mean"] / mse,
            wins_mae_vs_double=sum(
                row[key]["mae"] < row["double_delta"]["mae"] for row in rows.values()
            ),
            case_count=len(rows),
        )
    return out


def combine(folder):
    a = load(folder / "results.json")
    b = load(folder / "extra.json")
    c = load(folder / "stress.json")
    out = {"stills320": pool(a["stills"])}
    # Diagnostic subset of stills320, not four additional images.
    out["screens_subset320"] = pool(
        {
            name: q
            for name, q in a["stills"].items()
            if name.startswith(("banishers_", "upsidedown_"))
        }
    )
    for s in ("320", "640"):
        out["extra" + s] = pool(
            {n: r for n, r in b["cases"].items() if n.endswith("_" + s)}
        )
    out["movement"] = {
        k: dict(
            object_mae=q["mae"],
            temporal_mae=q["temporal_mae"],
            opening_mae=q["revealed_mae"],
            matched_tail=a["paired"][k]["excess_mae"],
            matched_gt2=a["paired"][k]["excess_fraction_gt2"],
            slow_excess=c["slow"]["quality"][k]["excess_mae"],
            reverse_excess=c["reverse"]["quality"][k]["excess_mae"],
        )
        for k, q in a["motion"].items()
    }
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    args = p.parse_args()
    print(json.dumps(combine(args.folder), allow_nan=False, indent=2))
