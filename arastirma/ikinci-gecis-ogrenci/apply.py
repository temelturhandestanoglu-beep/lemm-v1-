"""Input src + p1 only. Produce predictions for an external blind comparison."""

from pathlib import Path
import argparse
import numpy as np
from score import candidates

KEYS = ("student", "scalar", "adaptive", "double_delta")


def infer(pair, output, silver=False, all_models=False):
    with np.load(pair, allow_pickle=False) as inputs:
        src, p1 = inputs["src"], inputs["p1"]
    if src.shape != p1.shape or src.ndim not in (3, 4) or not src.size:
        raise ValueError("expected one H,W,3 pair or one T,H,W,3 pair")
    models = (
        candidates(Path(__file__).resolve().parent / "large")
        if silver
        else candidates()
    )

    def go(key):
        fn = models[key]
        if src.ndim == 3:
            return fn(src, p1)
        return np.stack([fn(a, b) for a, b in zip(src, p1)])

    results = {k: go(k) for k in (models if all_models else KEYS)}
    with Path(output).open("xb") as file:
        np.savez(file, **results)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pair", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--silver", action="store_true")
    p.add_argument(
        "--all-models",
        action="store_true",
        help="Include control paths and both other widths",
    )
    args = p.parse_args()
    infer(args.pair, args.output, args.silver, args.all_models)
