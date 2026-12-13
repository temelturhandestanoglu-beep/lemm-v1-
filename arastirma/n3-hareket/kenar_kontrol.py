"""Cheap alternatives for out-of-frame F5 coordinates, independent of any camera fit."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bolgesel_olcum as r  # noqa: E402


def controls(fields):
    h, w = fields.shape[1:3]
    x, y = r.b.grid(h, w)
    offsets = np.array([(dy, dx) for dy in (-8, 0, 8) for dx in (-8, 0, 8) if dy or dx])
    for field in fields[1:]:
        flow = field.astype('f')
        u, v = x+flow[..., 0], y+flow[..., 1]
        bad = (u < 0) | (u > w-1) | (v < 0) | (v > h-1)
        zero, clamp, local = flow.copy(), flow.copy(), flow.copy()
        zero[bad] = 0
        clamp[..., 0][bad] = u[bad].clip(0, w-1)-x[bad]
        clamp[..., 1][bad] = v[bad].clip(0, h-1)-y[bad]
        # Use the componentwise median of at least three observable neighbours.
        # Do not promote a result that also lands off-screen at the current pixel.
        i, j = np.nonzero(bad)
        di, dj = i[:, None]+offsets[:, 0], j[:, None]+offsets[:, 1]
        ok = (di >= 0) & (di < h) & (dj >= 0) & (dj < w)
        di, dj = di.clip(0, h-1), dj.clip(0, w-1)
        ok &= ~bad[di, dj]
        keep = ok.sum(1) >= 3
        mask = np.zeros_like(bad)
        if keep.any():
            comps = flow[di[keep], dj[keep]]
            comps[~ok[keep]] = np.nan
            estimate = np.nanmedian(comps, axis=1)
            iy, ix = i[keep], j[keep]
            xx, yy = ix+estimate[:, 0], iy+estimate[:, 1]
            valid = (xx >= 0) & (xx <= w-1) & (yy >= 0) & (yy <= h-1)
            mask[iy[valid], ix[valid]] = True
            local[mask] = estimate[valid]
        yield (dict(F5=flow, zero=zero, clamp=clamp, local=local), {},
               dict(zero=bad, clamp=bad, local=mask))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    for name in r.SCENES:
        frames, fields, truth, z, sha = r.inputs(args.data, name)
        result = r.score(name, frames, fields, truth, z, controls(fields))
        result.update(sha256=sha)
        (args.output / (name+'.json')).write_text(json.dumps(result, allow_nan=False)+'\n', encoding='utf-8')
        print(name, flush=True)
