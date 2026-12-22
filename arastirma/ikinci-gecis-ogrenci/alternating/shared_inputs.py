"""Read-only adapter for the shared, frozen benchmark. No fitting or selection."""

from pathlib import Path
import hashlib, json
import numpy as np

REV = "83959ac680bdce95a398d5eb0613af9cbefc3959"
ORIGINAL = ("witcher3", "satranc", "kar")
NAMES = ORIGINAL + ("alien", "waw_renk")


def clips(cla, folder, requested):
    expected = json.loads((cla / "sinav/karma.json").read_text())
    for k in ("S0", "S1"):
        with np.load(folder / f"{k}.npz", allow_pickle=False) as z:
            names = list(z["ad"])
            x, m = z["x"], z["mv"]
        for name in requested:
            i = names.index(name)
            a, b = x[i], m[i]
            h = {
                key: hashlib.sha256(val.tobytes()).hexdigest()
                for key, val in (("x", a), ("mv", b))
            }
            if h != expected[k][name]:
                raise ValueError(f"{k} {name}: hash mismatch")
            if (
                a.dtype != np.uint8
                or b.dtype != np.float16
                or a.shape != (10, 384, 640, 3)
                or b.shape != (10, 384, 640, 2)
            ):
                raise ValueError("format")
            yield k + "_" + name, a.astype("f") / 255, b.astype("f"), h


def coords(m):
    y, x = np.indices(m.shape[:2], dtype="f")
    return np.stack((x, y), -1) + m


def sampler(a, pos):
    # Floating-point bilinear, clamp each sample to a texel center.
    import torch

    src = torch.from_numpy(a).permute(2, 0, 1)[None]
    r = pos.copy()
    r[..., 0] = r[..., 0] * (2 / (a.shape[1] - 1)) - 1
    r[..., 1] = r[..., 1] * (2 / (a.shape[0] - 1)) - 1
    p = torch.nn.functional.grid_sample(
        src, torch.from_numpy(r)[None], padding_mode="border", align_corners=True
    )
    return p[0].permute(1, 2, 0).numpy()


def history(a, m):
    # Five-tap Catmull-Rom, temporal_history.glsl. No depth channel in the NPZ.
    if not m.any():
        return a
    pos = coords(m)
    c = np.floor(pos)
    t = pos - c
    p = t * t
    q = p * t
    w0 = (t + q) * (-0.5) + p
    w1 = 1.5 * q - 2.5 * p + 1
    w3 = 0.5 * (q - p)
    w2 = 1 - w0 - w1 - w3
    wc = w1 + w2
    mid = c + w2 / wc
    total = 0
    norm = 0
    for d, e in ((0, 1), (1, 0), (1, 1), (1, 2), (2, 1)):
        u, wx = ((c - 1, w0), (mid, wc), (c + 2, w3))[d]
        v, wy = ((c - 1, w0), (mid, wc), (c + 2, w3))[e]
        weight = wx[..., 0:1] * wy[..., 1:2]
        total = total + sampler(a, np.stack([u[..., 0], v[..., 1]], -1)) * weight
        norm = norm + weight
    return total / norm


def reference(net, x, m, offset):
    a = []
    b = []
    for t, f in enumerate(x):
        first = net(f, history(a[-1], m[t]) if t else None, offset + t)
        second = net(first, history(b[-1], m[t]) if t else None, offset + t)
        a.append(first)
        b.append(second)
    return np.stack(a), np.stack(b)
