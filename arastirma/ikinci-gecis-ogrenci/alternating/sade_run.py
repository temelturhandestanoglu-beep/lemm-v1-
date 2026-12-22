"""Run the pinned, external Sade class. All histories are the teacher's own raw output."""

import hashlib, importlib.util, argparse, time
from pathlib import Path
import numpy as np
import torch
from .capture import Masked, reference
from .input_gate import Motion
from .scenes import TRAIN, scene, warp
from .gate_run import SILVER, save_private, arguments, inputs

REV = "41f5f01395b56c863d442646bf54c48f5689cfde"
SHA = "cfc2b2ba67e9e72fd5b3d8e6a5037b8e8d4bf362a2d14a9ffe24316ef6f6de78"


def external(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError("use the pinned model/sade.py")
    spec = importlib.util.spec_from_file_location("sade", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.cv2.setNumThreads(1)
    return mod


def backward(flow, t):
    if flow.local is None:
        return flow.field[t]
    c = flow.local
    bg, fg = c["path"][max(0, t - 1)] - c["path"][t]
    return np.where(c["fg"][t, ..., None], fg, bg).astype("f")


def stream(mod, net, f):
    s = mod.Sade()
    slots = [None, None]
    count = [0, 0]
    for t, x in enumerate(f.x):
        calls = []

        def ag(girdi, gecis):
            j = gecis - 1
            calls.append(gecis)
            h = f.align(slots[j], t) if slots[j] is not None else None
            y = net(girdi / 255.0, h, count[j])
            slots[j] = y
            count[j] += 1
            return y * 255.0

        out = s.kare(x * 255.0, backward(f, t), ag)
        if calls != ([1, 2] if t == 0 else [1 + t % 2]):
            raise ValueError("pass order")
        yield out / 255.0, s.y[0] / 255.0, s.y[1] / 255.0


def motion_train(k):
    if k not in TRAIN:
        raise ValueError("train only")
    c = scene(k)
    for key in ("x", "path", "fg"):
        c[key] = np.concatenate((c[key], np.repeat(c[key][-1:], 11, 0)))
    for key in ("age", "exposed", "fast"):
        c[key] = np.concatenate(
            (c[key], np.zeros((11,) + c[key].shape[1:], c[key].dtype))
        )
    return c


def step_train(k, t0):
    if k not in TRAIN or t0 not in (3, 4):
        raise ValueError("train step")
    front, empty = scene(k, 128), scene(k, 128, empty=True)
    t = t0 + 12
    x = np.stack([front["x"][0]] * t0 + [empty["x"][0]] * 12)
    fg = np.zeros(x.shape[:-1], bool)
    fg[:t0] = front["fg"][0]
    exposed = np.zeros_like(fg)
    exposed[t0] = fg[0]
    return dict(
        x=x,
        path=np.zeros((t, 2, 2), int),
        fg=fg,
        exposed=exposed,
        age=exposed.astype("u1"),
    )


def clean_odd(net, c):
    # Independent normal two-pass sequence sampled at 0,1,3,5,... .
    # Same clock as Sade B. No injected histories, no slot substitution.
    a, b = None, None
    output = np.zeros_like(c["x"])
    prev = 0
    for seed, t in enumerate([0, *range(1, len(c["x"]), 2)]):
        a = net(c["x"][t], warp(a, c, t, prev) if t else None, seed)
        b = net(a, warp(b, c, t, prev) if t else None, seed)
        output[t] = b - a
        prev = t
    return output


def training(mod, net, c):
    f = Motion(c["x"], local=c)
    screen, A, B = map(np.stack, zip(*stream(mod, net, f)))
    data = dict(screen=screen, A=A, B=B, clean=clean_odd(net, c))
    for i, off in enumerate([1009, 2027], 1):
        a, b = reference(net, c, off)
        data["A" + str(i)] = a - c["x"]
        data["B" + str(i)] = b - a
    return data


def main():
    p = arguments()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--accelerated", action="store_true")
    p.add_argument("--shard", type=int, choices=(0, 1))
    p.add_argument("--train", action="store_true")
    args = p.parse_args()
    torch.set_num_threads(args.threads)
    if args.accelerated:
        from . import blocked

        blocked.install(64)
    net = Masked(args.weights)
    if net.sha != SILVER:
        raise ValueError("unexpected teacher")
    mod = external(args.source)
    dest = args.cache
    dest.mkdir(exist_ok=True, parents=True)

    def selected(i):
        return args.shard is None or i % 2 == args.shard

    if args.train:
        for k in TRAIN:
            if not selected(k):
                continue
            for t0 in (0, 3, 4):
                path = dest / f"train_{k}_{t0}.npz"
                if path.exists():
                    continue
                c = step_train(k, t0) if t0 else motion_train(k)
                start = time.time()
                save_private(path, **training(mod, net, c))
                print(path.name, round(time.time() - start, 2), flush=True)
    else:
        for i, (name, f, _) in enumerate(inputs(args)):
            if not selected(i):
                continue
            path = dest / (name + ".npz")
            if path.exists():
                continue
            start = time.time()
            screen, A, B = map(np.stack, zip(*stream(mod, net, f)))
            save_private(path, screen=screen, A=A, B=B)
            print(name, round(time.time() - start, 2), flush=True)


if __name__ == "__main__":
    main()
