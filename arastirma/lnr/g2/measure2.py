"""G2 surface measurements. X, T and their object-free twins are linear RGB."""
from pathlib import Path
import hashlib
import sys
import types

import numpy as np


def _luma(x):
    return .2126*x[..., 0] + .7152*x[..., 1] + .0722*x[..., 2]


def _mean(a):
    return float(np.mean(a, dtype=np.float64)) if a.size else None


def _area(row, name, mask):
    n = int(mask.sum())
    row[name+"_n"] = n
    row[name+"_coverage"] = n/mask.size if mask.size else None


def _measure(row, name, values, mask):
    _area(row, name, mask)
    row[name] = _mean(values[mask])


def _neighbors(a):
    p = np.pad(a, ((0, 0), (1, 1), (1, 1)), mode="edge")
    return [p[:, i:i+a.shape[1], j:j+a.shape[2]] for i in range(3) for j in range(3)]


def _box(a):
    return sum(_neighbors(a))/9


def _timeline(d):
    f, h, w = d["id"].shape
    iy, ix = np.indices((h, w), dtype=np.float32)
    u = ix + d["mv"][..., 0]
    v = iy + d["mv"][..., 1]
    inside = (u >= 0) & (u <= w-1) & (v >= 0) & (v <= h-1)
    u = np.where(inside, u, 0)
    v = np.where(inside, v, 0)
    j = np.rint(v).astype(int).clip(0, h-1)
    i = np.rint(u).astype(int).clip(0, w-1)
    k = np.maximum(np.arange(f)-1, 0)[:, None, None]

    def prev(a):
        return a[k, j, i]

    cut = d["cut"].astype(bool) | np.asarray(d.get("reset", False), bool)
    cut[0] = True
    hud = d["hud"].astype(bool)
    valid = d["valid"].astype(bool)
    mixed = d["mixed"].astype(bool)
    occ = d["occluded"].astype(bool)
    z, uv, ids = d["depth"], d["uv"], d["id"]
    pz = prev(z)
    ok_z = (z > 0) & (pz > 0) & (np.abs(pz-z) <= .06*np.maximum(pz, z))
    ok_uv = np.max(np.abs(prev(uv)-uv), axis=-1) <= .5001
    geo = np.isfinite(z) & (z > 0) & np.isfinite(uv).all(axis=-1) & (ids > 0)
    valid = valid & geo & prev(geo)
    ready = ~cut[:, None, None] & inside & valid & ~hud & ~prev(hud) & ~mixed
    reveal = ready & occ
    same = ready & ~occ & (ids == prev(ids)) & ok_uv & ok_z
    start = np.broadcast_to(np.arange(f)[:, None, None] == 0, inside.shape)
    reset = np.broadcast_to(np.asarray(d.get("reset", np.zeros(f)), bool)[:, None, None], inside.shape)
    labels = dict(start=start, reset=reset & ~start,
                  cut=d["cut"].astype(bool)[:, None, None] & ~start & ~reset,
                  outside=~inside, unavailable=inside & ~valid & ~cut[:, None, None],
                  mixed=mixed, depth_conflict=ready & ~occ & ~ok_z,
                  uv_conflict=ready & ~occ & ~ok_uv, reveal=reveal,
                  initial=np.broadcast_to(cut[:, None, None], inside.shape))
    return same, reveal, i, j, u, v, labels


def _carry(d, links, need_old=False):
    same, reveal, i, j = links[:4]
    age = np.zeros_like(same, dtype=np.int32)
    age[reveal] = 1
    old = np.zeros_like(d["x"]) if need_old else None
    for k in range(1, len(age)):
        prev = (k-1, j[k], i[k])
        before = age[prev]
        carry = same[k] & (before > 0)
        age[k, carry] = before[carry]+1
        if need_old:
            rgb = d["old"][k] if "old" in d else d["x"][prev]
            old[k, reveal[k]] = rgb[reveal[k]]
            old[k, carry] = old[prev][carry]
    return age, old


def ages(d):
    """Integer occlusion age, zero for pre-existing, unavailable or broken tracks."""
    return _carry(d, _timeline(d))[0]


def _warp_previous(a, u, v):
    f, h, w = a.shape[:3]
    x, y = u.astype(int), v.astype(int)
    r, b = np.minimum(x+1, w-1), np.minimum(y+1, h-1)
    ax, ay = (u-x).astype("f"), (v-y).astype("f")
    if a.ndim == 4:
        ax, ay = ax[..., None], ay[..., None]
    t = np.maximum(np.arange(f)-1, 0)[:, None, None]
    return ((1-ax)*a[t, y, x]+ax*a[t, y, r])*(1-ay) + (
        (1-ax)*a[t, b, x]+ax*a[t, b, r])*ay


def _temporal(row, d, error, links, age):
    same, _, i, j, u, v, labels = links
    for key, label in labels.items():
        _area(row, key, label)
    # Legacy diagnostic used a fixed sequence index, independent of surface age.
    legacy = d["valid"].astype(bool) & ~d["hud"].astype(bool) & ~labels["outside"]
    legacy &= ~labels["initial"] & (np.arange(len(age))[:, None, None] == 2)
    prev = np.maximum(np.arange(len(age))-1, 0)[:, None, None]
    jump = same & (age == 3) & (age[prev, j, i] == 2)
    # Only colors are bilinear. Categorical ages and identities never are.
    # A previous tap with the same material ID but a different age must not
    # contribute to the age-2 residual. Zero-weight taps are not inspected.
    all_two = np.ones_like(jump)
    for py in (np.floor(v).astype(int), np.ceil(v).astype(int)):
        for px in (np.floor(u).astype(int), np.ceil(u).astype(int)):
            all_two &= age[prev, py, px] == 2
    _area(row, "jump_mixed_age", jump & ~all_two)
    jump &= all_two
    delta = error - _warp_previous(error, u, v)
    flick = np.abs(_luma(delta))
    for name, mask in [("sequence_jump23", legacy), ("surface_jump23", jump)]:
        _measure(row, name, flick, mask)
        row[name+"_rgb"] = _mean(np.abs(delta[mask]))
        row[name+"_chroma"] = _mean(np.abs(delta[mask]-_luma(delta[mask])[:, None]))
    _measure(row, "flicker", flick, same)
    _measure(row, "dark_flicker", flick, same & (_luma(d["t"]) < .05))
    return flick


def _effects(row, name, a, b, mask, strong):
    active = mask & strong
    weak = mask & ~strong
    _area(row, name, mask)
    _area(row, name+"_effect", active)
    _measure(row, name+"_protect", np.abs(a), weak)
    z, q = a[active].astype("d"), b[active].astype("d")
    u, v, w = (float(np.sum(t)) for t in (z*z, q*q, z*q))
    row[name+"_target_norm2"] = v
    row[name+"_gain"] = w/v if v else None
    row[name+"_energy"] = u/v if v else None
    row[name+"_cos"] = w/(u*v)**.5 if u*v else None
    row[name+"_orthogonal"] = float(np.sqrt(np.mean((z-q*w/v)**2))) if v else None


def _traces(row, d, y, y0, age, old):
    unlit = (~d["changed"].astype(bool)
             & (np.max(np.abs(d["t"]-d["t0"]), axis=-1) <= 1e-5))
    direction = old-d["t0"]
    norm = np.sqrt(np.sum(direction**2, -1))
    _area(row, "changed", (age > 0) & ~unlit)
    _area(row, "ambiguous", (age > 0) & unlit & (norm < .02))
    mask = unlit & (norm >= .02) & (age > 0)
    projection = np.sum((y-y0)*direction, -1)/np.maximum(norm, .02)
    for suffix, span in (("1", age == 1), ("2", age == 2),
                         ("3_6", (age >= 3) & (age <= 6)), ("7p", age >= 7)):
        active = mask & span
        _measure(row, "background"+suffix, np.abs(y-d["t"]), active)
        for key, sign in (("ghost", 1), ("reverse", -1)):
            k = key+suffix
            values = np.maximum(sign*projection[active], 0.)
            _area(row, k, active)
            row[k] = _mean(values)
            row[k+"_p95"] = float(np.percentile(values, 95)) if values.size else None
            row[k+"_area"] = _mean(values > .001)
    for key, signal in (("decay", np.abs(projection)),
                        ("ghost_decay", projection), ("reverse_decay", -projection)):
        n = np.bincount(age[mask])
        over = np.bincount(age[mask], weights=np.maximum(signal[mask], 0)) > n*.001
        row[key] = int(np.flatnonzero(over).max(initial=0)) if n.size else None
        # A later reveal may still be unresolved even if an older track faded.
        last = np.any(mask[-1] & (signal[-1] > .001))
        row[key+"_censored"] = int(over[-1] or last) if n.size else None
        row[key+"_n"] = int(n.sum())


def _hud(row, x, y, t, hud):
    auto = (x.min(-1) > .93) & (np.ptp(x, axis=-1) < .005)
    delta = np.abs(y-x)
    _measure(row, "hud_mae", delta, hud)
    _measure(row, "hud_masked_mae", np.where(hud[..., None], 0, delta), hud)
    _measure(row, "hud_auto_mae", np.where(auto[..., None], 0, delta), hud)
    _measure(row, "hud_false_positive", auto, ~hud)
    _measure(row, "hud_miss", ~auto, hud)
    _measure(row, "hud_ring", np.abs(y-t), np.logical_or.reduce(_neighbors(hud)) & ~hud)
    row["hud_ring_mae"] = row.pop("hud_ring")
    _measure(row, "hud_auto_outside_mae", np.abs(np.where(auto[..., None], x, y)-t), ~hud)


def _recovery(row, d, residual, mask):
    flash = np.asarray(d.get("flash", np.zeros(len(mask))), bool)
    events = np.flatnonzero(flash & ~d["cut"].astype(bool))
    recovered = []
    for k in events:
        if not k:
            continue
        base = _mean(residual[k-1][mask[k-1]])
        if base is None:
            continue
        for j in range(k+1, len(mask)):
            if d["cut"][j] or flash[j]:
                break
            level = _mean(residual[j][mask[j]])
            if level is not None and level <= base+.001:
                recovered.append(j-k)
                break
    row.update(recovery=_mean(np.array(recovered)), recovery_n=len(recovered),
               recovery_events=len(events), recovery_censored=len(events)-len(recovered),
               recovery_coverage=len(recovered)/len(events) if len(events) else None)


def _gradient(a):
    dx = np.diff(a, axis=2, append=a[:, :, -1:])
    dy = np.diff(a, axis=1, append=a[:, -1:])
    return (np.abs(dx)+np.abs(dy))*.5


def score(d, y, y0):
    """T-only measurements. Inputs y, y0 are unmasked outputs of the same method."""
    x, t = d["x"], d["t"]
    for a in (x, t, d["x0"], d["t0"], y, y0):
        if a.shape != x.shape or not np.isfinite(a).all() or a.min() < 0 or a.max() > 1:
            raise ValueError("shape or linear SDR mismatch")
    links = _timeline(d)
    same = links[0]
    age, old = _carry(d, links, True)
    hud = d["hud"].astype(bool)
    bg = ~hud
    row = {"frames": len(x), "pixels": int(bg.size)}
    error = y-t
    lum = _luma(t)
    residual = _luma(error)
    texture = np.abs(residual-_box(residual))
    chroma = np.abs(error-residual[..., None])
    dark = lum < .05
    gradient = _gradient(residual)
    for key, value in (("mae", np.abs(error)), ("texture", texture),
                       ("gradient", gradient), ("luma", np.abs(residual)),
                       ("chroma", chroma), ("saturation", np.abs(np.ptp(t,-1)-np.ptp(y,-1)))):
        _measure(row, key, value, bg)
    _measure(row, "shadow", np.abs(residual), bg & (lum < .2))
    _measure(row, "black", np.abs(residual), bg & dark)
    _measure(row, "black_shift", residual, bg & dark)
    channel = np.broadcast_to(bg[..., None], x.shape)
    _measure(row, "clip", ((y <= 0) | (y >= 1)) & (t > 0) & (t < 1), channel)
    _measure(row, "extra_clip_x", ((y <= 0) | (y >= 1)) & (x > 0) & (x < 1), channel)
    _hud(row, x, y, t, hud)
    flick = _temporal(row, d, error, links, age)
    _traces(row, d, y, y0, age, old)
    _recovery(row, d, np.abs(residual), bg)
    a, b = y-x, t-x
    strong = (b*b).sum(-1) >= .01**2
    speed = np.linalg.norm(d["mv"], axis=-1)
    moving = same & (speed > .05)
    groups = dict(static=same & (speed <= .05), moving=moving,
                  slow=moving & (speed <= 1), fast=moving & (speed > 1),
                  new=(age > 0) & (age <= 2), dark=bg & dark,
                  contrast=bg & (_gradient(lum) > .1))
    u, v = np.moveaxis(d["mv"], -1, 0)
    for label, guide in (("x", u), ("y", v)):
        groups[label+"pos"] = moving & (guide > .05)
        groups[label+"neg"] = moving & (guide < -.05)
    for k in range(1, 7):
        mask = bg & (d["material"] == k)
        name = "mat"+str(k)
        groups[name] = mask
        _measure(row, name+"_flicker", flick, mask & same)
        row[name+"_chroma"] = _mean(chroma[mask])
        row[name+"_gradient"] = _mean(gradient[mask])
    for key, mask in groups.items():
        _effects(row, key, a, b, mask, strong)
        row[key+"_mae"] = _mean(np.abs(error[mask]))
        row[key+"_texture"] = _mean(texture[mask])
    # Exact integer screen lattice rather than UV material coordinates.
    for i in range(4):
        for j in range(4):
            sl = np.s_[:, j::4, i::4]
            key = f"phase{i}{j}"
            _effects(row, key, a[sl], b[sl], bg[sl], strong[sl])
            for suffix in ("", "_effect", "_protect"):
                k = key+suffix
                row[k+"_coverage"] = row[k+"_n"]/bg.size
    return row


def patch_score(fn):
    """Matched light/material coordinates before, during, and after camera translation."""
    offset = np.array([0]*4 + [1,2,3,4,3,2,1,0] + [0]*4)
    f, h, w = len(offset), 48, 48
    j, i = np.indices((h,w))
    u = i[None]-offset[:, None, None]
    v = np.broadcast_to(j, u.shape)
    x = np.stack([.22+.08*np.sin(u*.67), .25+.1*np.cos(v*.3),
                  .17+.12*((u+v)%2)], -1).astype("f")
    q = x + .04 + .015*np.sin(.4*u[..., None]).astype("f")
    flow = np.zeros((f,h,w,2), "f")
    flow[1:, ..., 0] = -np.diff(offset)[:, None, None]
    args = dict(x=x, cut=(np.arange(f) == 0), mv=flow, hud=np.zeros(u.shape, "f"),
                depth=np.full(u.shape, .6, "f"))
    y = fn(args)
    fixed = dict(args, x=np.repeat(x[:1], f, axis=0))
    constant = fn(dict(fixed, mv=np.zeros_like(flow)))
    changed_guide = fn(fixed)
    if any(a.shape != x.shape or not np.isfinite(a).all() for a in (y, constant, changed_guide)):
        raise ValueError("patch replay")
    row = dict(guide_only_max=float(np.max(np.abs(constant-changed_guide))))
    roi = (u >= 10) & (u < 34) & (v >= 12) & (v < 36)
    for tag, span in (("static", slice(0,4)), ("moving", slice(4,12)), ("stop", slice(12,16))):
        mask = roi[span]
        _effects(row, "paired_"+tag, (y-x)[span], (q-x)[span], mask, np.ones_like(mask))
    same_uv = (y-q)[roi].reshape(f,24,24,3)
    row["paired_flicker"] = _mean(np.abs(np.diff(_luma(same_uv), axis=0)))
    row["paired_stop_shift"] = _mean(np.abs(same_uv[-1]-same_uv[3]))
    return row


def reference_inventory(path=None, fn=None, a1=None):
    """Only invoke the frozen R1 appearance validator on a complete local capture."""
    files = ("capture.json", "r.json", "repeat.json", "x.npy", "r.npy", "repeat.npy",
             "valid.npy", "hud.npy", "skin.npy", "mv.npy")
    missing = [p for p in files if path is None or not (Path(path)/p).is_file()]
    row = dict(status="ÖLÇÜLMEDİ", missing_files=missing,
               required_runtime="CC_SILVER_AARDWOLD_OPTIMIZED layers=0 optimized=1 ACO "
               "fallback=0 mode=1 method=4 passes=2 preset=2 sade=3 power=2.00 "
               "pass_path=7 info_size>=376 FG=0 Original, R ve bağımsız R2")
    if missing:
        return row
    source = Path(a1) if a1 else Path(__file__).resolve().parent.parent
    # Load only the two frozen local sources. Avoid imports through a different
    # project called 'tools', and never create a bytecode file in A1.
    name = "_lnr_frozen_r1"
    module = types.ModuleType(name)
    module.__path__ = []
    sys.modules[name] = module
    try:
        frozen = dict(metrics="37aa50a7ecf369b88785a47eae3b67a20893aeac1a388e376c2c0d979b7906c9",
                      reference="c87168d44032356422d3640b624cba1731ce52900d6d32064e1b9f16b500c991")
        for key, digest in frozen.items():
            p = source/"tools"/(key+".py")
            sub = types.ModuleType(name+"."+key)
            sub.__package__ = name
            sys.modules[sub.__name__] = sub
            source_bytes = p.read_bytes()
            if hashlib.sha256(source_bytes).hexdigest() != digest:
                raise ValueError("frozen A1 source changed")
            exec(compile(source_bytes, str(p), "exec"), sub.__dict__)
        if fn is None:
            sub._load(Path(path))
        else:
            row["appearance"] = sub.compare(Path(path), fn)
        row.update(status="BELİRSİZ", structural_check=True)
    except (OSError, ValueError, ImportError, TypeError, KeyError) as exc:
        row.update(error=str(exc), structural_check=False)
    finally:
        for suffix in ("", ".metrics", ".reference"):
            sys.modules.pop(name+suffix, None)
    return row
