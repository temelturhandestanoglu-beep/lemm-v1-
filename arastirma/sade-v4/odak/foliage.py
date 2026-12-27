"""Bağımsız CPU sınaması. Koyu duvarda durup yeniden hareket eden yaprak ve ince teller."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[var] = "1"
import numpy as np

D = Path(__file__).resolve().parent
ROOT = D.parent
sys.path[:0] = [str(ROOT / "bagimsiz"), str(ROOT / "eksen")]
import directional as d
import axis
import echomodel
import mixmodel

q = d.q = d.load(ROOT / "koruma/quiet/quiet.py", "foliage_quiet")
SEED = 861079
EPS = 1.e-10
RATES = (30, 45, 60, 90)
BASE = ["V3", "shield", "arc", "bridge"]
CODES = ("raw", "fp16_rgb8")


def hashes(candidate):
    files = [Path(__file__), ROOT / "bagimsiz/directional.py", ROOT / "koruma/quiet/quiet.py",
             ROOT / "eksen/axis.py", ROOT / "eksen/evidence/joint.json", ROOT / "eksen/evidence/fit.json",
             ROOT / "omuz/candidates.py", D / "echomodel.py", D / "mixmodel.py",
             D / "evidence/weights.json", D / "evidence/gradweights.json"]
    if candidate:
        files += [candidate, candidate.parent / "evidence/residualweights.json"]
    return {str(p.resolve().relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def walls():
    y, x = q.R, q.C
    grain = np.random.default_rng(SEED).integers(-2, 3, size=y.shape)
    brick = 11 + grain + (x//11 + y//7) % 5
    bark = 19 + grain + 4*np.sin(.53*x + .4*np.cos(.6*y)) + ((x+3*y) % 7 == 0)*5
    return dict(brick=(brick[..., None] + [2, 0, -2])/255.,
                bark=(bark[..., None] + np.stack([3*np.cos(y), 2*np.sin(x), .1*x - 5], -1))/255.)


def sprite(kind):
    # 4×4 alt örnek. Değişen tel uzunlukları ve iki yana bakan sivri yapraklar.
    y, x = (np.indices((4*q.H, 4*q.W)) + .5)/4.
    x -= q.W/2
    z = np.zeros((*x.shape, 4))
    if kind == "hair":
        for i, length in enumerate((19, 27, 35, 23, 37, 30, 21, 33, 28)):
            u = (y-4.)/length
            arc = (i-4)*(1.25 + .85*u) + 2.7*np.sin(5.*u+i*.61) + u*3.
            ink = (u >= 0.) & (u < 1.) & (abs(x-arc) < .6-.4*u)
            z[ink] = (184, 93, 29, 1) if i % 2 else (54, 76, 152, 1)
    else:
        stem = .13*(y-22) + 1.7*np.sin(y*.2)
        z[(abs(x-stem) < .56) & (y >= 5) & (y < 43)] = (111, 76, 24, 1)
        for i, length in enumerate((5, 8, 12, 7, 14, 11, 9, 13, 7)):
            anchor = 8+4*i
            u = (-1)**i*(x-.13*(anchor-22)-1.7*np.sin(anchor*.2))/length
            v = y-anchor+.46*u*length
            ink = (u > 0.) & (u < 1.) & (abs(v) < (1.2+.25*(i%4))*np.sin(np.pi*u))
            z[ink] = (43, 146, 54, 1) if i % 2 else (152, 167, 38, 1)
    z[..., :3] /= 255.
    assert np.max(abs(x[z[..., 3] > 0])) < 20.
    return z


def path(sprite, hz):
    n, pause = hz//5, 2*hz//15
    offsets = np.r_[np.full(3, -66.), np.linspace(-66., 0., n+1), np.zeros(pause),
                    np.linspace(0., 66., n+1)[1:], np.full(5, 66.)]
    frames = []
    for dx in offsets:
        shift = round(dx*4)
        v = np.roll(sprite, shift, axis=1)
        if shift > 0:
            v[:, :shift] = 0.
        elif shift < 0:
            v[:, shift:] = 0.
        frames.append(v.reshape(q.H, 4, q.W, 4, 4).mean((1, 3)))
    rgba = np.stack(frames)
    stop = 3+n
    covered = rgba[..., 3] > 0.
    assert not covered[:4].any() and not covered[-6:].any()
    assert np.all(rgba[stop:stop+pause+1] == rgba[stop])
    close = np.lib.stride_tricks.sliding_window_view(
        np.pad(covered, ((0, 0), (2, 2), (2, 2))), (5, 5), axis=(1, 2)).any((-2, -1))
    bare = ~covered & q.CORE
    active = covered.any((1, 2))[:, None, None]
    times = np.arange(len(covered))[:, None, None]
    masks = dict(halo=bare & close, never=active & q.CORE & ~covered.any(0),
                 reveal=bare & np.roll(covered, 1, axis=0),
                 stop=bare & close & (times > stop) & (times <= stop+pause),
                 steps=bare & np.roll(bare, 1, axis=0) & (active | np.roll(active, 1, axis=0)))
    assert all(m.any() for m in masks.values())
    return rgba, stop+pause, masks


def display(t, candidate, names):
    x, p, b = t[:3]
    assert t[3] is None and not any(a.flags.writeable for a in t if isinstance(a, np.ndarray))
    extra = candidate.batch(t) if candidate else {}
    assert not (set(extra) & set(BASE))
    if not names:
        names.extend([*BASE, *extra])
    assert names == [*BASE, *extra]
    shield = axis.batch(t)["shield"]
    arc = mixmodel.batch(t)["arc"]
    bridge = echomodel.batch(t)["bridge"]
    # V3 çıktısı en son hesaplanır. Geçmiş yalnız d.step tarafından güncellenir.
    z = np.stack([b+q.boost(x, p, b), shield, arc, bridge, *extra.values()], axis=2)
    assert np.isfinite(z).all() and z.min() >= -EPS and z.max() <= 1.+EPS
    return z


def peaks(values, mask):
    # values has shape (N, methods). Positions use zero-based [frame, y, x].
    coords = np.argwhere(mask)
    counts = np.bincount(coords[:, 0])
    frames = np.flatnonzero(counts)
    starts = counts.cumsum()[frames]-counts[frames]
    means = np.add.reduceat(values, starts, axis=0)/counts[frames, None]
    return dict(peak=values.max(0).tolist(), pixel=coords[values.argmax(0)].tolist(),
                frame_mean=means.max(0).tolist(), frame=frames[means.argmax(0)].tolist())


def contrast(z, mask):
    # RMS luma difference on horizontal and vertical pairs in the same spatial mask.
    y = z @ q.L
    pieces = []
    for axis in (0, 1):
        v, m = np.moveaxis(y, axis, 0), np.moveaxis(mask, axis, 0)
        pieces.append(np.diff(v, axis=0)[m[1:] & m[:-1]])
    return np.sqrt(np.mean(np.concatenate(pieces)**2, axis=0)).tolist()


def score(fig, blank, rgba, still, masks):
    error = fig-blank
    out = {}
    for key in ("halo", "never", "reveal", "stop"):
        mask = masks[key]
        values = error[mask]
        out[key] = dict(mae=abs(values).mean((0, 2)).tolist(),
                        colour=abs(values[..., [0, 2]]-values[..., 1:2]).mean((0, 2)).tolist(),
                        **peaks(abs(values).max(-1), mask))
    mask = masks["steps"]
    t, y, x = np.where(mask)
    delta = error[t, y, x] - error[t-1, y, x]
    colour = delta[..., [0, 2]] - delta[..., 1:2]
    mag = abs(colour).max(-1)
    stable = mag[:, :1] < EPS
    new = stable & (mag > 1.+EPS)
    flagged = np.where(new, mag, 0.)
    locations = np.argwhere(mask)[flagged.argmax(0)].tolist()
    out["steps"] = dict(stable=int(stable.sum()), new=new.sum(0).tolist(),
                        rms=np.sqrt((colour**2).mean((0, 2))).tolist(),
                        new_peak=flagged.max(0).tolist(),
                        new_pixel=[p if any_new else None for p, any_new in zip(locations, new.any(0))],
                        **peaks(mag, mask))
    out["wall_contrast"] = contrast(blank[still], q.CORE & ~(rgba[..., 3]>0).any(0))
    out["stopped_contrast"] = contrast(fig[still], q.CORE)
    return out


def case(wall, op, phase, path_data, candidate, names):
    rgba, still, masks = path_data
    state = None
    cache = {}
    outputs = []
    for t, layer in enumerate(rgba):
        slot = (t+phase) % 2
        x = wall*(1.-layer[..., 3:])+layer[..., :3]
        args, state = d.step(x, op, slot, 0., state)
        if slot not in cache:
            assert t < 2
            cache[slot] = display(args, candidate, names)
        out = display(args, candidate, names)
        if t < 4 or t == len(rgba)-1:
            np.testing.assert_array_equal(out, cache[slot])
        outputs.append(out)
    fig = np.stack(outputs)
    blank = np.stack([cache[(t+phase)%2] for t in range(len(fig))])
    result = dict(frames=len(fig), stopped_at=still, counts={k:int(v.sum()) for k,v in masks.items()})
    for code in CODES:
        def encode(z):
            return 255.*z if code == "raw" else np.rint(255.*z.astype(np.float16).astype(float))
        result[code] = score(encode(fig), encode(blank), rgba, still, masks)
    return result


def summary(cases):
    out = {}
    for code in CODES:
        group = out[code] = {}
        for region in ("halo", "never", "reveal", "stop", "steps"):
            keys = ("rms", "peak", "new", "new_peak") if region == "steps" else ("mae", "colour", "peak")
            for field in keys:
                vals = np.array([case[code][region][field] for case in cases.values()])
                dif = vals-vals[:, :1]
                row = group[region+"_"+field] = dict(avg=vals.mean(0).tolist(),
                    worse=(dif>EPS).sum(0).tolist(), worst=dif.max(0).tolist(),
                    where=[list(cases)[i] for i in dif.argmax(0)], maximum=vals.max(0).tolist())
                if field == "new":
                    row["total"] = vals.sum(0).tolist()
        for key in ("wall_contrast", "stopped_contrast"):
            group[key] = np.mean([c[code][key] for c in cases.values()], 0).tolist()
    return out


def main():
    if not __debug__:
        raise RuntimeError("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path)
    opts = parser.parse_args()
    candidate = opts.candidate.resolve() if opts.candidate else None
    digest = hashes(candidate)
    module = d.load(candidate, "foliage_candidate") if candidate else None
    names, cases = [], {}
    for kind in ("hair", "leaves"):
        img = sprite(kind)
        for hz in RATES:
            trace = path(img, hz)
            for wall, value in walls().items():
                for op in q.MODELS:
                    for phase in q.PHASES:
                        key = f"{kind}/{hz}/{wall}/{op}/{phase}"
                        cases[key] = case(value, op, phase, trace, module, names)
            print(kind, hz, len(cases), flush=True)
    assert len(cases)==64 and hashes(candidate)==digest
    record = dict(scope="CPU 3.00, iki vekil, sıfır hareket vektörü, tam güven", seed=SEED,
                  names=names, sha256=digest, cases=cases, overall=summary(cases))
    (D/"evidence/foliage.json").write_text(json.dumps(record, separators=(",", ":"), allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
