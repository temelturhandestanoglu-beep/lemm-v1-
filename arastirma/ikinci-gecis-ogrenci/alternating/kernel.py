"""Pure NumPy inference. The wrapper and its selected weights also ship in tahmin.py."""

import numpy as np


def _prepare(x, olculen, gecis):
    if isinstance(gecis, (bool, np.bool_)):
        raise ValueError("gecis = 1 (A) or 2 (B)")
    if gecis in (1, "A", "a"):
        branch = "A"
    elif gecis in (2, "B", "b"):
        branch = "B"
    else:
        raise ValueError("gecis = 1 (A) or 2 (B)")
    x, m = np.asarray(x), np.asarray(olculen)
    if x.shape != m.shape or x.ndim < 1 or x.shape[-1] != 3:
        raise ValueError("use matching arrays ending in RGB")
    if x.dtype.kind != "f" or m.dtype.kind != "f":
        raise ValueError("expected normalized floating point arrays")
    if not (np.all((x >= 0) & (x <= 1)) and np.all(abs(m) <= 1)):
        raise ValueError("x must be in [0,1], measured delta in [-1,1]")
    return x.astype("f", copy=False), m.astype("f", copy=False), branch


def _run(x, m, d):
    if "gain" in d:
        return (m * np.float32(d["gain"])).clip(-1, 1)
    # Six inputs. Separate weights avoid a per-pixel branch for pass identity.
    a = np.concatenate(((x - 0.5) * 2, m * 16), -1)
    h = np.maximum(a @ d["w"] + d["b"], 0)
    return ((h @ d["v"] + d["c"]) / 16).clip(-1, 1)


def _params(raw):
    return {
        branch: {k: np.asarray(v, dtype="f") for k, v in p.items()}
        for branch, p in raw.items()
    }
