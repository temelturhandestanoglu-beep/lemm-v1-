"""Generate private source/P1/P2 triplets, with disjoint source families.

Only build the independent test split after choosing and freezing weights.
Run from this directory. Never commit the generated npz files or the NR weights.
"""

import argparse
import hashlib
import time
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
import torch

from middle import Middle, SilverMiddle
from outer import Outer, SilverOuter
from weights import Weights, SilverWeights

N = 320
TRAIN = (
    "coffee",
    "brick",
    "camera",
    "grass",
    "gravel",
    "motorcycle_left",
    "immunohistochemistry",
    "page",
)
VALID = ("chelsea", "coins")
EXTRA = {
    "banishers": "1c5630a031ed9513abc1040c2b0d817f6c87a4b922d6718934081eeeba162840",
    "upsidedown": "030966954f484de560de1b74ab29889d3f302214ca81a3a2ed13c99760604823",
}


class Teacher:
    """Network-domain approximation. Standard / 1.0. No host encode or compose."""

    def __init__(self, path, silver=False):
        w = SilverWeights(path) if silver else Weights(path)
        self.outer = SilverOuter(w) if silver else Outer(w)
        self.mid = SilverMiddle(w) if silver else Middle(w)
        self.sha = w.sha

    @torch.inference_mode()
    def __call__(self, src, history=None, seed=0):
        x, skips = self.outer.down(src, history, seed)
        return self.outer.up(self.mid(x), skips).half().float().numpy()


def stills(split, repo):
    from skimage import data

    names = {"train": TRAIN, "valid": VALID, "test": ("retina", "text", *EXTRA)}[split]
    for name in names:
        if name in EXTRA:
            p = repo / "images" / (name + ".png")
            if hashlib.sha256(p.read_bytes()).hexdigest() != EXTRA[name]:
                raise ValueError("Expected image from 470134b9: " + name)
            im = Image.open(p).convert("RGB")
        elif name == "motorcycle_left":
            im = Image.open(Path(data.data_dir) / "motorcycle_left.png").convert("RGB")
        else:
            im = Image.fromarray(getattr(data, name)()).convert("RGB")
        for j, anchor in enumerate(
            [0.5, 0.04, 0.96, 0.32] if split == "train" else [0.5, 0.06]
        ):
            side = int(N * (1.4 if j == 3 else 1))
            crop = ImageOps.fit(
                im,
                (side, side),
                method=Image.Resampling.LANCZOS,
                centering=(anchor, anchor),
            )
            x = np.asarray(crop, dtype=np.float32)[:N, :N] / 255
            if j == 1:
                x = x**1.45 * np.array([0.68, 0.78, 0.90], "f")
            elif j == 2:
                x = x**0.77 * np.array([1.12, 1.0, 0.84], "f")
            elif j == 3:
                x = x[:, ::-1] * np.array([0.78, 0.99, 0.77], "f")
            yield f"{name}_{j}", np.ascontiguousarray(x.clip(0, 1)[None]), None

    if split == "train":
        # Non-game colored geometry, gradients and strongly saturated thin edges.
        rng = np.random.default_rng(82)
        y, x = np.ogrid[:N, :N]
        for i in range(8):
            a = rng.uniform(0, 1, (1, 1, 3))
            b = rng.uniform(0, 1, (1, 1, 3))
            q = x[..., None] / N
            img = a * q + b * (1 - q) + y[..., None] * 0.0001
            for _ in range(42):
                u, v, r = rng.integers(0, N), rng.integers(0, N), rng.integers(1, 52)
                img[(x - u) ** 2 + (y - v) ** 2 < r * r] = rng.uniform(0, 1, 3)
            img[16::37, 28:193] = 0.95
            yield f"disks_{i}", img.clip(0, 1).astype("f")[None], None


def clips():
    """One test pair. Integer motion on the object. Same wall after t=5."""
    y, x = np.ogrid[:N, :N]
    rng = np.random.default_rng(6017)
    h = (
        0.4
        + 0.07 * np.sin(0.08 * y)
        + 0.08 * np.sin(0.031 * x)
        + rng.normal(0, 0.014, (N, N))
        - (x % 41 == 1) * 0.075
    )
    wall = (h[..., None] * np.array([1.0, 0.82, 0.68])).clip(0, 1).astype("f")
    u = np.minimum(np.arange(14), 5) * 15 + 72
    disk = (x - u[:, None, None]) ** 2 + (y - 169) ** 2 <= 44**2
    disk[6:] = False
    mask = np.zeros_like(disk)
    mask[1:7] = disk[:6] & ~disk[1:7]
    mask[7:] = disk[5]
    for name in ("object", "wall"):
        frames = np.repeat(wall[None], len(disk), axis=0)
        if name == "object":
            frames[disk] = [0.045, 0.16, 0.28]
            frames[disk & (y < 148)] = [0.78, 0.71, 0.36]
        yield name, frames, (mask, disk if name == "object" else np.zeros_like(disk))


def generate(net, frames, meta):
    # History is separate per real pass. No previous student output is fed back.
    a, b, t1, t2 = [], [], [], []
    for i, frame in enumerate(frames):

        def align(prev):
            if not prev or meta is None:
                return None
            old = prev[-1].copy()
            moving = meta[1][i]
            old[moving] = np.roll(old, 15, axis=1)[moving]
            return old

        ha, hb = align(a), align(b)
        ts = time.perf_counter()
        one = net(frame, ha, i)
        tm = time.perf_counter()
        two = net(one, hb, i)
        te = time.perf_counter()
        a.append(one)
        b.append(two)
        t1.append((tm - ts) * 1000)
        t2.append((te - tm) * 1000)
    return dict(
        src=frames,
        p1=np.stack(a),
        p2=np.stack(b),
        cpu_p1_ms=t1,
        cpu_p2_ms=t2,
        **({"mask": meta[0]} if meta else {}),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("weights", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--repo", type=Path, default=Path("../.."))
    p.add_argument(
        "--split", choices=["train", "valid", "test", "motion"], required=True
    )
    p.add_argument("--silver", action="store_true")
    args = p.parse_args()
    torch.set_num_threads(6)
    net = Teacher(args.weights, args.silver)
    dest = args.output / args.split
    dest.mkdir(exist_ok=True, parents=True)
    rows = clips() if args.split == "motion" else stills(args.split, args.repo)
    for name, frames, info in rows:
        d = generate(net, frames, info)
        if not (0 <= d["p2"].min() <= d["p2"].max() <= 1):
            raise ValueError("invalid network output")
        np.savez(dest / (name + ".npz"), teacher_sha=net.sha, key=name, **d)
        print(
            name,
            "P1/P2 MAE",
            round(float(np.abs(d["p1"] - d["p2"]).mean()) * 255, 4),
            "median CPU ms",
            round(np.median(d["cpu_p1_ms"]), 2),
            round(np.median(d["cpu_p2_ms"]), 2),
            flush=True,
        )


if __name__ == "__main__":
    main()
