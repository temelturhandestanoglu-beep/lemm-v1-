"""Generate the test-only grid. No learning, no new model file."""

from pathlib import Path
import torch
import argparse, time
import numpy as np
from .shared_inputs import clips, ORIGINAL, NAMES, reference
from .input_gate import Motion, captures
from .capture import Masked
from .scenes import TEST, PAIRED

SILVER = "2b41c888cf4155b8958c665ba64018ab0bd25c85fc71a2b6db86d0d04d1f7fbd"


def save_private(dest, **data):
    tmp = dest.with_suffix(".tmp")
    with tmp.open("wb") as f:
        np.savez(f, **data)
    tmp.replace(dest)


def inputs(args):
    if not args.local_only:
        for key, x, m, h in clips(args.cla, args.clips, args.names):
            yield key, Motion(x, m), None
    if args.shared_only:
        return
    for split, ids in (("test", TEST), ("paired", PAIRED)):
        for i in ids:
            with np.load(args.local / split / f"{i}.npz", allow_pickle=False) as z:
                if str(z["teacher"]) != SILVER or list(z["seeds"]) != [0, 1009, 2027]:
                    raise ValueError("incorrect teacher or seeds")
                if not bool(z["mask_on"]):
                    raise ValueError("mask OFF")
                data = {k: z[k] for k in ("x", "fg", "path", "age", "fast", "exposed")}
                first = (z["p1"][0], z["p2"][0])
            if split == "paired":
                with np.load(args.local / "test" / f"{i}.npz") as trial:
                    data["age"] = trial["age"]
            yield split + "_" + str(i), Motion(data["x"], local=data), first


def arguments():
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument(
        "--cla", type=Path, required=True, help="pinned Claude research directory"
    )
    p.add_argument(
        "--clips", type=Path, required=True, help="generated S0 and S1 NPZ location"
    )
    p.add_argument(
        "--local",
        type=Path,
        required=True,
        help="previous alternating experiment triplets",
    )
    p.add_argument("--names", nargs="+", choices=NAMES, default=list(ORIGINAL))
    p.add_argument("--local-only", action="store_true")
    p.add_argument("--shared-only", action="store_true")
    return p


def main():
    p = arguments()
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--threads", type=int, default=6)
    p.add_argument("--only-gates", action="store_true")
    p.add_argument("--accelerated", action="store_true")
    args = p.parse_args()
    torch.set_num_threads(args.threads)
    if args.accelerated:
        from . import blocked

        blocked.install(64)
    net = Masked(args.weights)
    if net.sha != SILVER:
        raise ValueError("expected Silver")
    root = args.root
    root.mkdir(exist_ok=True, parents=True)
    (root / "ref_v2").mkdir(exist_ok=True)
    (root / "gates").mkdir(exist_ok=True)
    for name, f, initial in inputs(args):
        if initial is None:
            for offset in (0, 1009, 2027):
                dest = (root / "ref_v2" if offset else root) / f"{name}_{offset}.npz"
                if not dest.is_file() and (not args.only_gates or offset == 0):
                    a, b = reference(net, f.x, f.field, offset)
                    save_private(dest, a=a.astype("f2"), b=b.astype("f2"))
                if offset == 0:
                    with np.load(dest, allow_pickle=False) as z:
                        initial = z["a"][0].astype("f"), z["b"][0].astype("f")
        for reset in (0, 1):
            dest = root / "gates" / f"{name}_h{reset}.npz"
            start = time.time()
            if dest.exists():
                continue
            signals = captures(net, f, *initial, bool(reset))
            save_private(dest, **{str(w): d for w, d in signals.items()})
            del signals
            print(name, reset, round(time.time() - start, 2), flush=True)


if __name__ == "__main__":
    main()
