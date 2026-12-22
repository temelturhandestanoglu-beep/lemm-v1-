"""Parametric moving layers, exact integer backward flow. No NR-dependent masks."""

from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
import hashlib

TRAIN = tuple(range(8))
VALID = (11, 12)
TEST = tuple(range(20, 30))
PAIRED = (20, 21, 24)
WARM = 3
LENGTH = WARM + 7
SETS = {"train": TRAIN, "valid": VALID, "test": TEST}


def shift(q, dx, dy):
    return np.roll(q, (int(dy), int(dx)), axis=(0, 1))


def warp(q, clip, t, s):
    """Follow the current surface from t to s, including t-2. Toroidal canvas.
    An occluded correspondence intentionally reads what was there, even if wrong.
    """
    bg, fg = clip["path"][t] - clip["path"][s]
    return np.where(clip["fg"][t, ..., None], shift(q, *fg), shift(q, *bg))


def noise(rng, n, grid):
    a = rng.uniform(-1, 1, (grid, grid)).astype("f")
    return np.asarray(Image.fromarray(a).resize((n, n), Image.Resampling.BILINEAR))


def material(rng, n, k):
    y, x = np.mgrid[:n, :n]
    # Surface albedo: fine and coarse structure, slats, grout and signage.
    p = noise(rng, n, 4 + k % 5)
    h = noise(rng, n, 20) + 0.45 * noise(rng, n, n)
    cells = ((x + (y // 27 % 2) * 19) % 39 < 2) | (y % 27 < 2)
    grain = p * 0.20 + h * 0.074 + np.sin(0.33 * x + 0.14 * y) * 0.028
    if k % 3 == 0:
        grain -= cells * 0.17
    if k % 3 == 1:
        grain += 0.07 * ((x + 2 * y) % 21 < 7)
    lo, hi = rng.uniform(0.04, 0.82, (2, 3))
    if k % 2:
        hi = lo[::-1].copy()
    mix = noise(rng, n, 6)[..., None] * 0.5 + 0.5
    rgb = lo * (1 - mix) + hi * mix + grain[..., None]
    rgb[6::31, 16 : n // 2] = [0.84, 0.82, 0.66]
    return np.clip(rgb * (0.48 + 0.21 * (k % 5)), 0.01, 0.98).astype("f")


def test_texture(k, n, repo):
    # These sources are loaded only for independent post-freeze tests.
    from skimage import data

    if k in (20, 21):
        from dataset import EXTRA

        name = ("banishers", "upsidedown")[k - 20]
        path = repo / "images" / (name + ".png")
        if hashlib.sha256(path.read_bytes()).hexdigest() != EXTRA[name]:
            raise ValueError("wrong screenshot")
        im = Image.open(path)
    elif k == 24:
        import matplotlib

        im = Image.open(
            Path(matplotlib.get_data_path()) / "sample_data/grace_hopper.jpg"
        )
    elif k == 27:
        im = Image.open(Path(data.data_dir) / "color.png")
    else:
        im = Image.fromarray(
            {22: data.retina, 23: data.text, 25: data.moon, 26: data.horse}[k]()
        )
    return (
        np.array(
            ImageOps.fit(im.convert("RGB"), (n, n), Image.Resampling.LANCZOS), dtype="f"
        )
        / 255
    )


def scene(k, n=256, repo=None, empty=False):
    if k not in TRAIN + VALID + TEST:
        raise ValueError("unknown sequence")
    rng = np.random.default_rng(71229 + k)
    bg = test_texture(k, n, repo) if k in TEST and k < 28 else material(rng, n, k)
    texture = material(rng, n, k + 5)
    y, x = np.mgrid[:n, :n]
    step = (0, 1, 2, -2, 4)[k % 5]
    dy = (0, 1, -1)[k % 3]
    v = round(n * (0.061 + 0.011 * (k % 4)))
    # Each source has a distinct material/shape/speed. Reverse after four steps
    # in selected sequences. First two steps establish both histories.
    sign = 1 if k % 2 == 0 else -1
    b0 = n // 2 - sign * int(0.265 * n)
    fg = []
    frames = []
    path = []
    age = []
    new = []
    fast = []
    for t in range(LENGTH):
        u = max(0, t - 2)
        dist = 8 - u if (k % 3 == 1 and u > 4) else u
        bx, by = t * step, t * dy
        cx = b0 + sign * dist * v
        cy = n // 2 + int(0.044 * n * np.sin(u * 0.8 + k))
        path.append([[bx, by], [cx, cy]])
        xx, yy = (x - cx) / n, (y - cy) / n
        shape = (
            ((xx / 0.176) ** 2 + (yy / 0.316) ** 2 < 1)
            if k % 2
            else ((abs(xx) < 0.15) & (abs(yy) < 0.31))
        )
        if k % 3 == 2:
            shape &= ~((xx > 0.04) & (yy < -0.08))
        if empty:
            shape.fill(False)
        # Moving light on the background. Two levels of radiance and tint.
        light = ((x - bx) % n - 0.52 * n) ** 2 + ((y - by) % n - 0.101 * n) ** 2 < (
            0.092 * n
        ) ** 2
        frame = shift(bg, bx, by).copy()
        if 2 <= u <= 4 or u == 7:
            frame[light] = np.clip(
                frame[light] * 0.47 + np.array([0.51, 0.23, 0.04]), 0, 1
            )
        tint = np.array([0.09, 0.12, 0.17] if k % 2 else [0.81, 0.66, 0.46])
        obj = shift(texture, cx, cy) * 0.51 + tint * 0.49
        obj[(x - cx) % 15 == 0] = 0.94
        frame[shape] = obj[shape]
        exposed = changed = np.zeros_like(shape)
        ages = np.zeros_like(shape, dtype=np.uint8)
        if t:
            old = shift(fg[-1], step, dy)
            exposed = (~shape) & old
            changed = (
                (~shape)
                & (~old)
                & (np.max(abs(frame - shift(frames[-1], step, dy)), axis=-1) > 24 / 255)
            )
            prev = shift(age[-1], step, dy)
            ages = np.where((prev > 0) & (prev < 6) & ~shape, prev + 1, 0).astype("u1")
            ages[exposed | changed] = 1
        if t < WARM:
            ages.fill(0)
            exposed.fill(False)
            changed.fill(False)
        new.append(exposed)
        fast.append(changed)
        age.append(ages)
        fg.append(shape)
        frames.append(frame)
    return dict(
        x=np.stack(frames),
        fg=np.stack(fg),
        path=np.array(path),
        age=np.stack(age),
        exposed=np.stack(new),
        fast=np.stack(fast),
    )
