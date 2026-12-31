"""G2-T CPU research recurrence on the frozen spatial prediction.

Only X, cut and optional guides enter inference. Geometry truth and targets
are read by fit and stress, never by run or diagnose.
"""
import hashlib
from pathlib import Path
import time

import numpy as np
import torch
from torch.nn import functional as F

from measure2 import _timeline, ages, score, patch_score


GUIDES = ("true", "none", "estimate", "noDepth", "noFlow", "zero", "wrong",
          "lag", "half", "inverted", "invalidDepth", "reset",
          "opposite", "double", "outside", "nanFlow")
MODES = ("off", "simple", "geometry", "learned")


def _resize(a, h, w):
    iy = ((np.arange(h)+.5)*a.shape[1]/h).astype(int)
    ix = ((np.arange(w)+.5)*a.shape[2]/w).astype(int)
    return a[:, iy[:, None], ix[None, :]]


def _guides(d, guide):
    if guide not in GUIDES:
        raise ValueError("guide")
    f, h, w, _ = d["x"].shape
    flow = "mv" in d and guide not in ("none", "noFlow")
    depth = "depth" in d and guide not in ("none", "estimate", "noDepth")
    mv = np.zeros((f,h,w,2), "f")
    z = np.zeros((f,h,w), "f")
    if flow:
        a = np.asarray(d["mv"], "f")
        if a.shape != mv.shape:
            raise ValueError("motion shape")
        mv[:] = a
    if depth:
        a = np.asarray(d["depth"], "f")
        if a.shape != z.shape:
            raise ValueError("depth shape")
        z[:] = a
    if guide == "zero":
        mv.fill(0)
    elif guide == "opposite":
        mv *= -1.
    elif guide == "double":
        mv *= 2.
    elif guide == "outside":
        mv[...,0] = w+1
    elif guide == "nanFlow":
        mv.fill(np.nan)
    elif guide == "wrong":
        mv *= -2.
    elif guide == "lag":
        mv[1:] = mv[:-1].copy()
        mv[0] = 0.
    elif guide == "estimate":
        # Controlled corruption of supplied flow, not a real optical-flow solver.
        mv = _resize(np.round(mv[:, ::4, ::4]*2)*.5, h, w)
        mv[4::4] = mv[3:-1:4]
        mv[5::5] = 0.
    elif guide == "half":
        mv = _resize(mv[:, ::2, ::2]/2., h, w)*2.
        z = _resize(z[:, ::2, ::2], h, w)
    elif guide == "inverted":
        reversed_z = 1-z
        z = 1-reversed_z
    elif guide == "invalidDepth":
        z[1::2, :, ::2] = np.nan
    cut = np.asarray(d["cut"])
    if cut.shape != (f,) or not np.isin(cut, (0,1)).all():
        raise ValueError("cut flags")
    flags = np.empty((f,h,w,2), "f")
    flags[:] = flow, depth
    return np.concatenate((mv, z[...,None], flags), -1), (cut.astype(bool) | (guide == "reset"))


def _grid(mv):
    _, h, w, _ = mv.shape
    yy, xx = torch.meshgrid(torch.arange(h), torch.arange(w), indexing="ij")
    uv = torch.stack((xx,yy), -1) + mv
    size = mv.new_tensor([w,h])
    valid = ((uv >= 0) & (uv <= size-1)).all(-1, keepdim=True)
    return (uv+.5)*(2/size)-1, valid


def _warp(value, grid):
    return F.grid_sample(value.permute(0,3,1,2), grid, mode="bilinear",
                         padding_mode="border", align_corners=False).permute(0,2,3,1)


def _unroll(x, spatial, guides, cut, mode, weights):
    if mode not in MODES:
        raise ValueError("mode")
    current = spatial-x
    prev = current[:,0]
    outputs, contributions, coefficients = [], [], []
    mv, depth, flags = torch.split(guides, [2,1,2], -1)
    valid_z = torch.isfinite(depth) & (depth >= 0) & (depth <= 1)
    depth = torch.where(valid_z, depth, 0.)
    for i in range(x.shape[1]):
        delta = current[:,i]
        if i == 0 or mode == "off":
            gate = torch.zeros_like(delta[...,:1])
            extra = torch.zeros_like(delta)
        else:
            vector = mv[:,i]
            valid_mv = (vector.abs() <= 32768.).all(-1, keepdim=True)
            vector = torch.where(valid_mv, vector, 0.)
            grid, inside = _grid(vector)
            valid = valid_mv & inside & ~cut[:,i,None,None,None]
            old = _warp(prev, grid)
            if mode == "simple":
                gate = .30*valid.float()
            else:
                # Reject invalid depth data even when only a partial tap is invalid.
                zold = _warp(depth[:,i-1], grid)
                diff_z = (zold-depth[:,i]).abs()
                valid &= valid_z[:,i] & (_warp((~valid_z[:,i-1]).float(), grid) == 0)
                valid &= diff_z <= .03
                diff_x = (_warp(x[:,i-1], grid)-x[:,i]).abs().amax(-1, keepdim=True)
                if mode == "geometry":
                    gate = .30*(1.-10*diff_x).relu()*(.5+.5*flags[:,i,...,:1])
                else:
                    diff_d = (old-delta).abs().amax(-1, keepdim=True)
                    speed = torch.linalg.vector_norm(vector, dim=-1, keepdim=True)
                    phi = torch.cat((torch.ones_like(diff_x), 10*diff_x, 10*diff_d,
                                     diff_z/.03, speed/8., flags[:,i]), -1)
                    gate = .5*torch.sigmoid((phi*weights).sum(-1, keepdim=True))
                gate = gate*valid
            extra = gate*(old-delta)
        prev = delta+extra
        outputs.append(spatial[:,i]+extra)
        contributions.append(extra)
        coefficients.append(gate)
    return torch.stack(outputs, 1), torch.stack(contributions, 1), torch.stack(coefficients, 1)


def _checked(x, shape):
    x = np.asarray(x, "f")
    if x.shape != shape or not np.isfinite(x).all() or x.min() < 0 or x.max() > 1:
        raise ValueError("expected shape-matched linear SDR")
    return np.ascontiguousarray(x)


@torch.no_grad()
def diagnose(d, spatial_fn, mode, fit_result, guide="true"):
    shape = d["x"].shape
    if len(shape) != 4 or min(shape) < 1 or shape[-1] != 3:
        raise ValueError("RGB series")
    x = _checked(d["x"], shape)
    guides, cut = _guides(d, guide)
    weights = None
    if mode == "learned":
        if not fit_result or fit_result.get("version") != "G2T-1":
            raise ValueError("G2-T gate")
        weights = torch.tensor(fit_result["weights"], dtype=torch.float32)
        if weights.shape != (7,) or not torch.isfinite(weights).all():
            raise ValueError("gate shape or value")
    spatial = _checked(spatial_fn(x), shape)
    result, extra, gate = _unroll(*(torch.from_numpy(a)[None] for a in (x,spatial,guides,cut)),
                                  mode, weights)
    return dict(y=result[0].clamp(0,1).numpy(), spatial=spatial-x, history=extra[0].numpy(),
                weight=gate[0,...,0].numpy(), preclip=result[0].numpy())


def run(d, spatial_fn, mode, fit_result, guide="true"):
    return diagnose(d, spatial_fn, mode, fit_result, guide)["y"]


def _training_masks(d):
    # Match spatial training support. Reject a temporal-loss term also when
    # any positive-weight source tap belongs to a masked target.
    bg = ~d["hud"].astype(bool) & ~np.asarray(d.get("ambiguous", False), bool)
    same, _, _, _, u, v, _ = _timeline(d)
    valid = same & bg
    prev = np.maximum(np.arange(len(bg))-1, 0)[:, None, None]
    for py in (np.floor(v).astype(int), np.ceil(v).astype(int)):
        for px in (np.floor(u).astype(int), np.ceil(u).astype(int)):
            valid &= bg[prev, py, px]
    return bg, valid


def _prepared(path, spatial_fn):
    with np.load(path, allow_pickle=False) as data:
        d = dict(data)
    x = d["x"]
    if len(x) < 3 or min(x.shape[1:3]) < 24:
        raise ValueError("need at least 3x24x24")
    spatial = _checked(spatial_fn(x), x.shape)
    age = ages(d)
    bg, valid = _training_masks(d)
    return dict(x=x, t=d["t"], spatial=spatial, cut=d["cut"].astype(bool),
                bg=bg, new=(age == 1)|(age == 2),
                valid=valid, mv=d["mv"],
                **{name:_guides(d, name)[0] for name in ("none", "estimate", "true")})


def _batch(rng, data):
    batch = []
    for mode in ("none", "estimate", "true", "true"):
        d = data[int(rng.integers(len(data)))]
        f,h,w = d["x"].shape[:3]
        k,j,i = (int(rng.integers(n)) for n in (f-2,h-23,w-23))
        window = np.s_[k:k+3, j:j+24, i:i+24]
        part = {key:d[key][window] for key in ("x","t","spatial","bg","valid","new","mv")}
        part.update(guides=d[mode][window], cut=d["cut"][k:k+3])
        batch.append(part)
    return {key:torch.from_numpy(np.stack([item[key] for item in batch])) for key in batch[0]}


def _loss(batch, weights):
    raw, _, gate = _unroll(batch["x"], batch["spatial"], batch["guides"],
                            batch["cut"], "learned", weights)
    error = raw-batch["t"]
    bg = batch["bg"]
    terms = {}

    def term(label, vals, mask):
        n = mask.sum().item()
        value = ((vals*vals+1e-6).sqrt().mean(-1)*mask).sum()/max(n,1)
        terms[label] = float(value.detach()) if n else None
        terms[label+"_n"] = int(n)
        return value

    pixel = term("pixel", error, bg)
    reveal = term("young", error, batch["new"] & bg)
    # Ground truth vectors are used only in the loss, even for A and B.
    grid, inside = _grid(batch["mv"][:,1:].flatten(0,1))
    aligned = _warp(error[:,:-1].flatten(0,1),grid)
    mask = batch["valid"][:,1:].flatten(0,1) & inside[...,0]
    temporal = term("temporal", error[:,1:].flatten(0,1)-aligned, mask)
    loss = pixel+.25*(reveal+temporal)
    terms.update(weight_mean=float(gate[:,1:].mean().detach()), loss=float(loss.detach()))
    return loss, terms


def fit(train_paths, spatial_fn):
    start = time.perf_counter()
    paths = sorted(map(Path, train_paths))
    if not paths or any("exam" in p.parts or "dev" in p.parts for p in paths):
        raise ValueError("training split only")
    data = [_prepared(path, spatial_fn) for path in paths]
    rng = np.random.default_rng(391)
    w = torch.tensor(rng.normal(0,.02,7), dtype=torch.float32, requires_grad=True)
    initial = w.tolist()
    optimizer = torch.optim.Adam([w], lr=.04)
    curve = []
    for step in range(1, 81):
        optimizer.zero_grad()
        loss, terms = _loss(_batch(rng, data), w)
        if not torch.isfinite(loss):
            raise ArithmeticError("temporal loss")
        loss.backward()
        if not torch.isfinite(w.grad).all():
            raise ArithmeticError("temporal gradient")
        optimizer.step()
        curve.append(dict(step=step, **terms))
    return dict(version="G2T-1", training_mask="visible-unambiguous-v2", weights=w.tolist(), initial=initial, params=7, seed=391,
                steps=80, clips=4, shape=[3,24,24], optimizer="Adam", lr=.04, precision="fp32",
                spatial_sha256=hashlib.sha256(b"".join(d["spatial"].tobytes() for d in data)).hexdigest(),
                loss_weights=dict(pixel=1, young=.25, temporal=.25), curve=curve,
                train=[p.stem for p in paths], seconds=time.perf_counter()-start)


def _stability(spatial_fn, result):
    """192 frames, fixed material, sudden light, pan reversal, rest, then reset."""
    f, h, w = 192, 24, 24
    j, i = np.indices((h, w))
    offset = np.zeros(f)
    offset[65:97] = np.arange(1,33)
    offset[97:129] = np.arange(31,-1,-1)
    u = i-offset[:,None,None]
    v = np.broadcast_to(j, u.shape)
    x = np.stack((.33+.27*np.sin(u*.5), .2+.1*np.cos(v*.42), .18+.09*((u+v)%2)), -1)
    x[55] = np.minimum(2.4*x[55], 1.)
    mv = np.zeros((f,h,w,2), "f")
    mv[1:,...,0] = -np.diff(offset)[:,None,None]
    d = dict(x=x.astype("f"), mv=mv, depth=np.full((f,h,w), .5, "f"),
             cut=np.isin(np.arange(f), [0, 175]))
    spatial = _checked(spatial_fn(d["x"]), d["x"].shape)
    report = {}
    for mode in MODES:
        z = diagnose(d, lambda _: spatial, mode, result)
        deviation = np.abs(z["y"]-spatial).max(axis=(1,2,3))
        stop = deviation[129:175]
        report[mode] = dict(frames=f, static_drift=float(deviation[:55].max()),
                            flash=float(deviation[55]), flash_after=float(deviation[56]),
                            reversal=float(deviation[97]), stop_first=float(stop[0]),
                            stop_last_above=int(np.flatnonzero(stop > .001).max(initial=-1)+1),
                            stop_end=float(stop[-1]), reset_error=float(deviation[175]),
                            peak_w=float(z["weight"].max()))
    return report


def stress(dev_paths, spatial_fn, fit_result):
    """Return JSON-compatible measurements only. Caller chooses the run directory."""
    start = time.perf_counter()
    keys = ("mae", "texture", "chroma", "clip", "hud_mae", "surface_jump23", "sequence_jump23",
            "flicker", "dark_flicker", "recovery", "ghost1", "reverse1", "ghost2", "reverse2",
            "ghost3_6", "reverse3_6", "ghost7p", "reverse7p")
    variants = [(mode, "true") for mode in MODES] + [("learned", g) for g in GUIDES if g != "true"]
    rows = {}
    for path in sorted(map(Path, dev_paths)):
        if "exam" in path.parts:
            raise ValueError("stress on development data only")
        with np.load(path, allow_pickle=False) as data:
            d = dict(data)
        twin = dict(x=d["x0"], cut=d["cut"], mv=d["mv0"], depth=d["depth0"])
        spatial, spatial0 = spatial_fn(d["x"]), spatial_fn(twin["x"])
        table = {}
        for mode, guide in variants:
            main = diagnose(d, lambda _: spatial, mode, fit_result, guide)
            y0 = run(twin, lambda _: spatial0, mode, fit_result, guide)
            measured = score(d, main["y"], y0)
            fields = {name:measured[name] for key in keys
                      for name in (key, key+"_n", key+"_coverage")}
            fields.update({name:measured[name] for name in (
                "moving_gain", "moving_effect_n", "static_gain", "static_effect_n",
                "moving_target_norm2", "static_target_norm2", "decay", "decay_censored",
                "recovery_censored")})
            preclip = main["preclip"]
            fields.update(weight_mean=float(main["weight"].mean()),
                          spatial_abs=float(np.abs(main["spatial"]).mean()),
                          history_abs=float(np.abs(main["history"]).mean()),
                          preclip_oob=float(np.mean((preclip < 0) | (preclip > 1))))
            table[mode+"/"+guide] = fields
        rows[path.stem] = table
    patch = {mode:patch_score(lambda d:run(d, spatial_fn, mode, fit_result)) for mode in MODES}
    stability = _stability(spatial_fn, fit_result)
    return dict(split="dev", rows=rows, patch=patch, stability=stability,
                seconds=time.perf_counter()-start)
