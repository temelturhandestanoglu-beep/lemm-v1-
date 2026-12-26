"""Can a tiny RGB correction improve existing 1.00 results? Error statistics only."""
import json
import argparse
from pathlib import Path

import numpy as np

from projection import rgb, MODELS, FACE, num

# Fixed before fitting. One bin per channel, per input interval of 32 codes,
# and per signed range of actual NR edit. No position or scene index as feature.
BREAKS = np.array([-64, -32, -16, -8, -4, -2, 0, 1, 3, 5, 9, 17, 33, 65])
BINS = 8*(len(BREAKS)+1)


def rows(root, family, h):
    inp = rgb(root, h, family, "Input")
    amd = rgb(root, h, family, "AMD")
    nv = rgb(root, h, family, "NV")
    s, w = h//45, 16*h//9
    x, y, fw, fh = (k*h//1440 for k in FACE)
    for r in range(45):
        sl = np.s_[r*s:(r+1)*s]
        idx = ((inp[sl]//32)*(len(BREAKS)+1)
               + np.searchsorted(BREAKS, amd[sl]-inp[sl], side="right"))
        face = ((np.arange(r*s, (r+1)*s)[:, None] >= y)
                & (np.arange(r*s, (r+1)*s)[:, None] < y+fh)
                & (np.arange(w) >= x) & (np.arange(w) < x+fw))
        train = ((np.arange(w)//s + r) % 2 == 0)
        yield train, amd[sl], nv[sl]-amd[sl], idx, face


def fit(root, family, h):
    total, weight = np.zeros((2, 3, BINS))
    for train, _, correction, idx, _ in rows(root, family, h):
        for ch in range(3):
            ix = idx[:, train, ch].ravel()
            total[ch] += np.bincount(ix, correction[:, train, ch].ravel(), minlength=BINS)
            weight[ch] += np.bincount(ix, minlength=BINS)
    offset = np.clip(total.sum(axis=1)/weight.sum(axis=1), -.5, .5)
    # Shrink by 64 zero-error samples for sparsely populated bins.
    table = np.clip(np.rint(total/(weight+64)), -1, 1).astype(np.int16)
    return offset, table


def score(root, family, h, model):
    offset, table = model
    # Report only held-out odd tiles, with both their endpoints for any edge.
    s = h//45
    names = ("base", "bias_float", "bias_rgb8", "conditional_rgb8")
    sums = {k: np.zeros(9) for k in names}
    tiles = {k: [] for k in names}
    n = nf = ne = 0
    for train, amd, correction, idx, face in rows(root, family, h):
        valid = ~train
        face = face[:, valid]
        nv_delta = correction[:, valid]
        lo = -amd[:, valid]
        hi = 255+lo
        n += nv_delta.size
        nf += face.sum()*3
        for name, add in zip(names, [0.0, offset, np.rint(offset),
                                     table[np.arange(3), idx[:, valid]]]):
            d = np.clip(add, lo, hi)-nv_delta
            d = d.astype(np.float64)
            sq = d*d
            dy = (d @ np.array([.2126, .7152, .0722])).reshape(s, 40, s)
            dx2 = np.diff(dy, axis=2)**2
            dy2 = np.diff(dy, axis=0)**2
            if name == "base":
                ne += dx2.size+dy2.size
            chroma = np.abs(d[:, :, (0, 2)]-d[:, :, 1:2])
            sums[name] += np.array([sq.sum(), abs(d).sum(), sq[face].sum(), chroma.sum(),
                                    dx2.sum()+dy2.sum(), np.count_nonzero(d+nv_delta),
                                    *d.sum(axis=(0, 1))])
            tiles[name].extend(sq.reshape(s, 40, s, 3).mean(axis=(0, 2, 3)))
    out = {}
    for name, acc in sums.items():
        t = np.array(tiles[name])
        out[name] = {
            "rmse": num(np.sqrt(acc[0]/n)), "mae": num(acc[1]/n),
            "face_rmse": num(np.sqrt(acc[2]/nf)),
            "chroma_mae": num(acc[3]*1.5/n), "edge_rmse": num(np.sqrt(acc[4]/ne)),
            "changed_channels_pct": num(100*acc[5]/n),
            "bias_rgb": [num(3*v/n) for v in acc[6:]],
            "worse_tiles": int(np.sum(t > np.array(tiles["base"])+1e-10)),
            "worst_rmse": num(np.sqrt(max(t))),
        }
    if n != 1800*s*s*3 or len(tiles["base"]) != 1800 or nf <= 0:
        raise ValueError("unexpected split")
    return out


def study(root):
    out = {}
    for model in MODELS:
        # Only 1080p even tiles determine the two candidates.
        offset, table = fitted = fit(root, model, 1080)
        out[model] = {"offset": list(map(num, offset)), "nonzero_bins": int(np.count_nonzero(table)),
                      "holdout1080": score(root, model, 1080, fitted),
                      "holdout1440": score(root, model, 1440, fitted)}
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    print(json.dumps(study(p.parse_args().directory), indent=2, allow_nan=False))
