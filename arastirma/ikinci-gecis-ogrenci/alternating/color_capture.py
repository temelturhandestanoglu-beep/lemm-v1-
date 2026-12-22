"""Extra cache for the eight procedural training sources and matching object-free replays.
The teacher is fixed. The screening rules do not change the network or its histories.
"""

from pathlib import Path
import argparse, time
import numpy as np
import torch
from .scenes import TRAIN, scene
from .sade_run import external, stream
from .input_gate import Motion, captures, combine
from .capture import Masked, reference
from .gate_run import SILVER, save_private


def source(net, mod, c):
    f = Motion(c["x"], local=c)
    screen, A, B = map(np.stack, zip(*stream(mod, net, f)))
    a, b = reference(net, c, 1009)
    _, r2 = reference(net, c, 2027)
    p, q = reference0(net, c)
    m = captures(net, f, p, q, False, widths=())[-1]
    raw = combine(f, m, -1, False)[0]
    return dict(screen=screen, A=A, B=B, r1=b, r2=r2, raw=raw)


def reference0(net, c):
    a = net(c["x"][0], None, 0)
    return a, net(a, None, 0)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    p.add_argument("source", type=Path)
    p.add_argument("weights", type=Path)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--shard", type=int, choices=(0, 1))
    p.add_argument("--accelerated", action="store_true")
    a = p.parse_args()
    torch.set_num_threads(a.threads)
    if a.accelerated:
        from . import blocked

        blocked.install(64)
    net = Masked(a.weights)
    if net.sha != SILVER:
        raise ValueError("teacher")
    mod = external(a.source)
    a.cache.mkdir(exist_ok=True, parents=True)
    for k in TRAIN:
        if a.shard is not None and k % 2 != a.shard:
            continue
        for empty in (0, 1):
            path = a.cache / f"{k}_{empty}.npz"
            if path.exists():
                continue
            start = time.time()
            c = scene(k, empty=bool(empty))
            save_private(path, **source(net, mod, c))
            print(k, empty, round(time.time() - start, 2), flush=True)


if __name__ == "__main__":
    main()
