"""Extra depth-veto test for the frozen G2-T pilot. No retraining or oracle guides."""
from pathlib import Path
import numpy as np
import torch

from measure2 import score
from temporal2 import _grid, _warp, run


def guard(d):
    if "mv" not in d or "depth" not in d:
        return d
    mv = torch.tensor(d["mv"], dtype=torch.float32)
    depth = torch.tensor(d["depth"], dtype=torch.float32)[...,None]
    cut = torch.as_tensor(d["cut"], dtype=torch.bool)
    conflicts = torch.zeros_like(depth, dtype=torch.bool)
    grid, inside = _grid(mv[1:])
    old = _warp(depth[:-1], grid)
    conflicts[1:] = (inside & ~cut[1:,None,None,None] & ((old-depth[1:]).abs() > .03))
    blocked = inside & (_warp(conflicts[:-1].float(),grid) > 1e-5)
    # Tell the existing gate to exclude exactly these backward correspondences.
    mv[1:][blocked[...,0]] = float("nan")
    return dict(d, mv=mv.numpy())


def compare(dev_paths, spatial_fn, frozen):
    rows = {}
    for p in sorted(map(Path, dev_paths)):
        if "exam" in p.parts:
            raise ValueError("diagnostic uses development split only")
        with np.load(p, allow_pickle=False) as data:
            d = dict(data)
        x = {k:d[k] for k in ("x","cut","depth","mv")}
        twin = dict(x=d["x0"], depth=d["depth0"], mv=d["mv0"], cut=d["cut"])
        prediction = spatial_fn(x["x"])
        prediction0 = spatial_fn(twin["x"])
        rows[p.stem] = {}
        for key, mode, select in (("off", "off", lambda d:d),
                                  ("learned", "learned", lambda d:d),
                                  ("guarded", "learned", guard)):
            y = run(select(x), lambda _:prediction, mode, frozen)
            y0 = run(select(twin), lambda _:prediction0, mode, frozen)
            r = score(d, y, y0)
            keys = ("ghost1","reverse1","ghost2","reverse2","flicker","surface_jump23","mae")
            rows[p.stem][key] = {k+s:r[k+s] for k in keys for s in ("","_n","_coverage")}
    return rows
