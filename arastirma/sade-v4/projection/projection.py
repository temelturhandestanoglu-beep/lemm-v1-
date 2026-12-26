"""Measure sensitivity to the amplitude of historical one-pass NR edits.

Only quadratic error moments are evaluated. No new image is produced.
"""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image


PINS = {
    "HDInput": "2958569275cb995a79b492bcb8871cf2f7cf3e4e852c5630e420497ee56e3470",
    "Input": "d4f82eb79989dcf459c54b60c15c3424302e5eb2e55b4f48010745223c16f5b5",
    "HDSilverAMD": "0e62cad68cc2358a76aceb29e017d5b827cb7311c31b94210970ff0059218abd",
    "HDSilverNV": "8d5cb3cc1f3c5e47f8191a155c7c94e3eee1111739c403a54aae2a54f7f477b2",
    "HDSmallAMD": "7c6a2720e0743a834e18f00be08febabd57e464d03aa3f9d3160691ce4079cde",
    "HDSmallNV": "8fdaf826def6beacdd9de4da4bff00ee8a8c682a31a0fad6dac5775f30fc58b2",
    "SilverAMD": "e1e4cfe8a7d42ee0b4f6ae3034e3b71a429b5e0e8006bf5bc6bbc19faf7b42b0",
    "SilverNV": "a0d55e69f7af46c45aac8ba2939d2e020dfd1e5b9f08a2a0ce0b07c2c8b52baa",
    "SmallAMD": "2296e38c9ad2dd7d9aa133c5fa2f8cc8148d082166313f33a968a67a57f0d2b9",
    "SmallNV": "6a5884cd5ad2651854b6569860be15fbe4e50ae4ca7879cf293bfa4a8f1c8e48",
}

MODELS = {"Small": "310.9.16", "Silver": "310.8.0"}
GAINS = (0.90, 1.0, 1.05, 1.10, 1.25)
# Hand-selected face rectangle around the eyes, cheek and mouth (no skin mask).
FACE = (1252, 704, 48, 52)


def rgb(root, height, family, side):
    width = height*16 // 9
    prefix = "HD" if height == 1080 else ""
    if side == "Input":
        key = prefix + side
        location = "310.8.0/single-frame-inputs"
        suffix = ""
    else:
        key = prefix + family + side
        location = MODELS[family] + "/single-frame-outputs"
        suffix = "_nvidia" if side == "NV" else "_dlssnr-amd"
    f = root / location / f"{width}x{height}{suffix}.png"
    if not f.exists():
        f = root / (key + ".png")
    data = f.read_bytes()
    if hashlib.sha256(data).hexdigest() != PINS[key]:
        raise ValueError(f"unexpected input bytes for {key}")
    with Image.open(io.BytesIO(data)) as im:
        if im.size != (width, height) or im.mode != "RGB":
            raise ValueError(f"wrong size or format for {key}")
        return np.asarray(im, dtype=np.int16)


def reduce_terms(err, edit, axis=None):
    # Returns [E(err^2), E(err*edit), E(edit^2)].
    return np.stack([np.mean(np.multiply(x, y, dtype=np.float64), axis=axis)
                     for x, y in ((err, err), (err, edit), (edit, edit))])


def edge_terms(err, edit):
    y = np.array([.2126, .7152, .0722])
    a, b = err @ y, edit @ y
    out = np.zeros(3)
    count = 0
    for axis in (0, 1):
        da, db = np.diff(a, axis=axis), np.diff(b, axis=axis)
        out += da.size*reduce_terms(da, db)
        count += da.size
    return out/count


def coefficients(root, family, h):
    amd = rgb(root, h, family, "AMD")
    err = amd - rgb(root, h, family, "NV")
    edit = amd - rgb(root, h, family, "Input")
    step = h // 45
    shape = (45, step, 80, step, 3)
    tiles = reduce_terms(err.reshape(shape), edit.reshape(shape), axis=(1, 3, 4))
    full = tiles.mean(axis=(1, 2))
    x, y, w, height = (k*h//1440 for k in FACE)
    region = np.s_[y:y+height, x:x+w]
    face = reduce_terms(err[region], edit[region])
    edge = edge_terms(err, edit)
    return full, tiles, face, edge


def optimal(m):
    if m[2] <= 0:
        raise ValueError("unidentifiable gain, no edit")
    return 1.0 - m[1]/m[2]


def rmse(m, gain):
    k = gain-1
    return np.sqrt(np.maximum(m[0] + k*(2*m[1] + k*m[2]), 0.0))


def num(n):
    return round(float(n), 7)


def row(terms, gain):
    full, tiles, face, edge = terms
    rt = rmse(tiles, gain)
    return {
        "gain": num(gain),
        "rgb_rmse": num(rmse(full, gain)),
        "face_rmse": num(rmse(face, gain)),
        "edge_rmse": num(rmse(edge, gain)),
        "tile_rmse_p95": num(np.percentile(rt, 95)),
        "tile_rmse_max": num(rt.max()),
        "worse_tiles": int(np.sum(rt > rmse(tiles, 1)+1e-10)),
    }


def study(root):
    result = {}
    for family in MODELS:
        # Fit on 1080p only and freeze before reading 1440p.
        train = coefficients(root, family, 1080)
        gain = optimal(train[0])
        for h in (1080, 1440):
            terms = train if h == 1080 else coefficients(root, family, h)
            a, b, c = terms[0]
            # NGX edit = AMD edit - residual.
            cosine = (c-b)/math.sqrt(c*(c+a-2*b))
            result[family + str(h)] = {
                "edit_cosine": num(cosine),
                "fixed": [row(terms, q) for q in GAINS],
                "fit1080": row(terms, gain),
                "local_lower_bound": row(terms, optimal(terms[0])) if h == 1440 else None,
            }
    return result


def checks():
    rng = np.random.default_rng(16)
    for _ in range(50):
        err, edit = rng.integers(-255, 256, (2, 4, 8, 5, 8, 3), dtype=np.int16)
        full = reduce_terms(err, edit)
        tiny = reduce_terms(err, edit, (1, 3, 4))
        for q in GAINS + (optimal(full),):
            exact = np.sqrt(np.mean((err+(q-1.0)*edit)**2, axis=(1, 3, 4)))
            np.testing.assert_allclose(rmse(tiny, q), exact, rtol=1e-12)
            np.testing.assert_allclose(rmse(full, q), np.mean(exact**2)**.5, rtol=1e-12)
            if rmse(full, q) < rmse(full, optimal(full))-1e-10:
                raise ArithmeticError("fitted gain")
    np.testing.assert_allclose(optimal(reduce_terms(-0.25*edit, edit)), 1.25)
    try:
        optimal(reduce_terms(err, np.zeros_like(err)))
    except ValueError:
        return
    raise ArithmeticError("empty edit accepted")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    checks()
    print(json.dumps(study(p.parse_args().directory), indent=2, allow_nan=False))
