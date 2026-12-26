"""Fixed single-pixel controls using measured NR edits, no image output."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "projection"))
from projection import FACE, MODELS, rgb, num


# No trained parameters. The half-step ensures there are no ties on input codes.
RULES = {"channel": (32, 16), "relative": (12, 8), "extreme": (64, 32), "shared": (16, 8)}


def terms(a, x):
    # a is standard Mochi, x the original. Both signed integer SDR codes.
    d = a - x
    yield "channel", d
    yield "relative", d[..., ::2] - d[..., 1:2]
    yield "extreme", a[..., ::2] - a[..., 1:2]
    # Exploratory second round. A green-channel proxy with common RGB change.
    yield "shared", d[..., 1:2]


def bounded(name, a, q):
    if name == "shared":
        # One common amount, even if one channel is at the boundary.
        v = np.clip(q, -a.min(axis=2, keepdims=True), 255-a.max(axis=2, keepdims=True))
        return np.broadcast_to(v, a.shape)
    channels = a if name == "channel" else a[..., ::2]
    return np.clip(q, -channels, 255-channels)


def adjust(value, positive, threshold, width):
    sign = 1 if positive else -1
    # For GPU arithmetic fold both constants into saturate(fma(v,k,b)).
    z = sign*value.astype(np.float32)/width + (.5 - (threshold-.5)/width)
    return -sign*np.clip(z, 0, 1)


def controls():
    rng = np.random.default_rng(124)
    vals = np.arange(-510, 511, dtype=np.int16)
    a = rng.integers(0, 256, (256, 256, 3), dtype=np.int16)
    x = rng.integers(0, 256, a.shape, dtype=np.int16)
    for name, v in terms(a, x):
        t, w = RULES[name]
        for positive in (False, True):
            k = 1 if positive else -1
            np.testing.assert_array_equal(np.rint(adjust(vals, positive, t, w)),
                                          -k*(k*vals >= t))
            s = adjust(v, positive, t, w)
            # Only channels where the final sum stays inside [0,255].
            # The relative rule can move a red/blue value at an endpoint.
            ref = a if name in ("channel", "shared") else a[..., ::2]
            add = bounded(name, a, s)
            if name == "shared":
                np.testing.assert_array_equal(add[..., 0], add[..., 1])
                np.testing.assert_array_equal(add[..., 1], add[..., 2])
            if np.any(add < -ref) or np.any(add > 255-ref) or np.max(abs(add)) != 1:
                raise ValueError("correction outside range or never active")
    # Uniform edits must leave the relative rule idle.
    flat = np.full_like(a, 75)
    np.testing.assert_array_equal(dict(terms(flat+8, flat))["relative"], 0)


def error_summary(residual, delta, h):
    # All statistics of the error, never writing image data.
    e = residual.astype(np.float32)
    if delta is not None:
        step = 1 if delta.shape[-1] == 3 else 2
        e[..., ::step] += delta
    x, y, w, fh = (v*h//1440 for v in FACE)
    face = e[y:y+fh, x:x+w]
    yerr = e[..., 0]*.2126 + e[..., 1]*.7152 + e[..., 2]*.0722
    dx = np.diff(yerr, axis=1)
    dy = np.diff(yerr, axis=0)
    edge = np.sqrt(((dx*dx).sum(dtype=np.float64)+(dy*dy).sum(dtype=np.float64))/(dx.size+dy.size))
    s = h//45
    tile_mse = np.square(e.reshape(45, s, 80, s, 3)).mean(axis=(1, 3, 4), dtype=np.float64)
    row = {
        "rms": num(np.sqrt(tile_mse.mean())),
        "face": num(np.sqrt(np.mean(face*face, dtype=np.float64))),
        "edge": num(edge),
        "chroma": num(abs(e[..., ::2]-e[..., 1:2]).mean(dtype=np.float64)),
        "worst": num(np.sqrt(tile_mse.max())),
    }
    return row, tile_mse


def run(root, family, h):
    a = rgb(root, h, family, "AMD")
    x = rgb(root, h, family, "Input")
    residual = a-rgb(root, h, family, "NV")
    base, tiles = error_summary(residual, None, h)
    result = {"base": base}
    for name, v in terms(a, x):
        for pos in (True, False):
            q = adjust(v, pos, *RULES[name])
            q = bounded(name, a, q)
            out = {}
            for typ, shift in (("float", q), ("rgb8", np.rint(q))):
                row, m = error_summary(residual, shift, h)
                row.update(worse_tiles=int(np.sum(m > tiles)),
                           changed=int(np.count_nonzero(np.any(shift != 0, axis=2))))
                if row["changed"] == 0:
                    raise ValueError("inactive rule on this reference")
                out[typ] = row
            result[name+("+" if pos else "-")] = out
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    root = parser.parse_args().directory
    controls()
    results = {name+str(h): run(root, name, h) for h in (1080, 1440) for name in MODELS}
    print(json.dumps(results, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
