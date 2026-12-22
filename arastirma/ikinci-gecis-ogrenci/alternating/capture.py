"""Generate private temporal slices. No student feedback or use of P2 by the fast path."""

from pathlib import Path
import argparse
import numpy as np
import time
from .scenes import scene, warp, SETS, PAIRED


def reference(net, c, offset=0):
    a = []
    b = []
    for t, x in enumerate(c["x"]):
        p1 = net(x, warp(a[-1], c, t, t - 1) if t else None, t + offset)
        p2 = net(p1, warp(b[-1], c, t, t - 1) if t else None, t + offset)
        a.append(p1)
        b.append(p2)
    return np.stack(a), np.stack(b)


def alternate(net, c):
    history = [None, None]
    last = None
    measured = []
    other = []
    for t, x in enumerate(c["x"]):
        j = t % 2
        old = warp(last, c, t, t - 1) if t else np.zeros_like(x)
        inp = (x + old).clip(0, 1) if j else x
        h = warp(history[j], c, t, t - 2) if t >= 2 else None
        y = net(inp, h, t)
        history[j] = y
        last = y - inp
        measured.append(last)
        other.append(old)
    return np.stack(measured), np.stack(other)


class Masked:
    def __init__(self, path):
        from dataset import Teacher

        self.net = Teacher(path, silver=True)
        self.sha = self.net.sha

    def __call__(self, x, h, seed):
        # RenoDX FollowPass1. Both invocations use the same controls.
        import torch

        with torch.inference_mode():
            a, skips = self.net.outer.down(x, h, seed, automatic_mask=True, tone=1.0)
            return self.net.outer.up(self.net.mid(a), skips).half().float().numpy()


def main():
    import torch

    p = argparse.ArgumentParser()
    p.add_argument("weights", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("split", choices=tuple(SETS) + ("paired",))
    p.add_argument("--repo", type=Path, default=Path("../.."))
    args = p.parse_args()
    paired = args.split == "paired"
    dest = args.data / args.split
    dest.mkdir(exist_ok=True, parents=True)
    torch.set_num_threads(6)
    net = Masked(args.weights)
    for k in (PAIRED if paired else SETS[args.split]):
        start = time.time()
        c = scene(k, repo=args.repo, empty=paired)
        m, other = alternate(net, c)
        a, b = reference(net, c)
        if args.split in ("test", "paired"):
            # Two independent target histories. The online path sees only t.
            c["seeds"] = np.array([0, 1009, 2027])
            c["first1"], c["r1"] = reference(net, c, 1009)
            c["first2"], c["r2"] = reference(net, c, 2027)
        np.savez(
            dest / f"{k}.npz",
            **c,
            m=m,
            other=other,
            p1=a,
            p2=b,
            teacher=net.sha,
            mask_on=True,
            id=k,
        )
        print(
            args.split,
            k,
            round(time.time() - start, 2),
            np.count_nonzero(c["age"]),
            flush=True,
        )


if __name__ == "__main__":
    main()
