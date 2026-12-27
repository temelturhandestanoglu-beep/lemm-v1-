"""Frozen held-out partial reveal, lit surface and sudden stop. No candidate imports."""
import os
import sys
sys.dont_write_bytecode = True
for token in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[token] = "1"
from pathlib import Path
import hashlib
import numpy as np
import blind
import surface_metrics

D = Path(__file__).resolve().parent
q = blind.q
RATES = (32, 56, 88)
SCENES = ("slit", "matched", "different", "shadow")
GUIDES = ("true", "late", "missing")
SEED = 460681
WARM, TAIL = 4, 6
H, W = 17, 29
Y, X = np.indices((H, W))
CENTRE = (X == 14) & (Y == 8)
CORE = (abs(X-14) <= 9) & (abs(Y-8) <= 4)
EPS = 1.e-10


def wall():
    rng = np.random.Generator(np.random.PCG64(SEED))
    grain = rng.integers(-2, 3, size=(H, W))
    l = 15. + grain + 2.*np.sin(.57*X-.73*Y) + 3.*((3*Y+X)%17 < 3)
    rgb = np.stack((l+1.6*np.cos(.34*Y), l+1., l+2.7*np.sin(.27*X+.1*Y)), -1)
    assert rgb.min() > 6. and rgb.max() < 26.
    return rgb/255.


def measure_masks(alpha, n, pause):
    t, y, x = np.where((np.arange(len(alpha)) >= WARM)[:, None, None] & CORE)
    occupied = alpha > 0.
    bare = ~occupied[t, y, x]
    prior = ~occupied[t-1, y, x]
    assert not occupied[:WARM].any() and not occupied[-TAIL-1:].any()
    assert (occupied[1:].astype(int)-occupied[:-1].astype(int) > 0).sum(0).max() == 1
    first = np.flatnonzero(occupied[:, CORE].any(-1))[0]
    stopped = (t >= WARM+n) & (t < WARM+n+pause)
    partial = (alpha[t, y, x] > 0.) & (alpha[t, y, x] < 1.)
    centre = CENTRE[y, x]
    masks = dict(all=t >= WARM, first=t == first, moving=(t < WARM+n) | ((t >= WARM+n+pause)
                 & (t < WARM+2*n)), stopped=stopped, halt=t == WARM+n, partial=partial,
                 partial_stop=partial & stopped, centre=centre, centre_stop=centre & stopped,
                 resume=t == WARM+n+pause, tail=t >= WARM+2*n)
    changes = ~occupied[1:] & occupied[:-1]
    for i in range(TAIL+1):
        masks["age"+str(i)] = (t > i) & changes[t-i-1, y, x]
    assert all(z.any() for z in masks.values())
    assert len({masks["age"+str(i)].sum() for i in range(TAIL+1)}) == 1
    assert masks["age0"].sum() == (occupied.any(0) & CORE).sum()
    assert bare[masks["age6"]].all()
    windows = np.lib.stride_tricks.sliding_window_view(occupied, (5,5), axis=(1,2))
    clear = ~windows[t, y-2, x-2].any((1,2))
    solid = alpha >= .5
    links = []
    for axis in (1, 2):
        cut = solid != np.roll(solid, -1, axis)
        sel = cut & (CORE & np.roll(CORE, -1, axis-1))
        a = np.argwhere(sel)
        b = a.copy()
        b[:, axis] += 1
        pairs = np.stack((a, b), axis=1)
        links.append(np.where(solid[tuple(a.T)][:,None,None], pairs, pairs[:, ::-1]))
    pairs = np.concatenate(links)
    assert solid[tuple(pairs[:,0].T)].all() and not solid[tuple(pairs[:,1].T)].any()
    return (t, y, x), masks, bare, prior, clear, {"all": pairs}


def draw(scene, hz):
    assert scene in SCENES and hz in RATES
    base = wall()
    n, pause = hz//4, hz//8
    assert n == 2*pause
    pos = np.r_[np.full(WARM, -7.), np.linspace(-7.,17.5,n+1)[1:], np.full(pause,17.5),
                np.linspace(17.5,36.,pause+1)[1:], np.full(TAIL,36.)]
    # Exact horizontal pixel footprint per scanline. Width of opaque sheet is 6.5 pixels.
    u = X-pos[:,None,None]-.3125*(Y-8)
    alpha = np.clip(3.75-abs(u), 0., 1.)
    if scene == "slit":
        alpha[:, Y == 8] = 0.
    coating = np.where((Y < 8)[...,None], [121.,42.,84.], [33.,138.,105.])/255.
    if scene == "matched":
        coating[Y == 8] = base[8,14]
    elif scene == "different":
        coating[Y == 8] = [151./255.,45./255.,78./255.]
    elif scene == "shadow":
        coating = .43*base
    frames = base + alpha[...,None]*(coating-base)
    stop = slice(WARM+n, WARM+n+pause)
    assert not np.diff(frames[stop],axis=0).any() and frames.min() > 0. and frames.max() < 1.
    assert (alpha[stop, 8, 14] == (0. if scene == "slit" else .25)).all()
    same = np.all(frames[:, 8, 14] == base[8,14])
    assert same == (scene in ("matched","slit"))
    exact = np.where((alpha >= .5) & (scene != "shadow"), np.r_[0., -np.diff(pos)][:,None,None], 0.)
    exact[exact == 0.] = 0.
    if scene == "shadow":
        assert not exact.any()
        guides = {"true":exact}
    else:
        inside = alpha >= .5
        edge = (alpha > 0.) & (alpha < 1.)
        for axis in (1, 2):
            for k in (1,-1):
                edge |= np.roll(inside,k,axis) != inside
        guides = dict(true=exact, late=np.roll(exact,1,axis=0), missing=np.where(edge,0.,exact))
        assert all((guides[k][:, CORE] != exact[:, CORE]).any() for k in GUIDES[1:])
    return frames, guides, measure_masks(alpha,n,pause)


def warp(z, dx):
    if not dx.any():
        return z
    x = np.clip(X+dx, 0., W-1.)
    lo = x.astype(int)
    a = (x-lo)[...,None]
    return z[Y,lo]*(1.-a) + z[Y,np.minimum(W-1, lo+1)]*a


def step(x, slot, op, dx, prior):
    a = q.model(x, op)
    b = q.model(a, op)
    saved = [a-x, b-a] if prior is None else [warp(v,dx) for v in prior]
    own, other = saved[slot], saved[1-slot]
    p = np.clip(x+other,0.,1.) if slot else a
    r = q.model(p, op) if slot else np.clip(a+other,0.,1.)
    saved[slot] = r-p if slot else p-x
    args = (x,p,r,None,slot,other,own,np.ones_like(dx),np.zeros_like(dx),np.stack((dx,np.zeros_like(dx)),-1))
    for v in args:
        if isinstance(v,np.ndarray):
            v.flags.writeable = False
    return args, saved, q.model(b, op)


def check():
    digest = hashlib.sha256()
    count = frames = 0
    for hz in RATES:
        p = {}
        for scene in SCENES:
            a, guides, layout = draw(scene,hz)
            p[scene] = a
            digest.update(a)
            for v in guides.values():
                digest.update(v)
                assert (X[CORE]+v[:, CORE]).min() >= 0. and (X[CORE]+v[:, CORE]).max() <= W-1
            for z in layout[1].values():
                digest.update(z)
            for z in layout[2:5]:
                digest.update(z)
            digest.update(layout[5]["all"])
            count += len(guides)*4
            frames += len(guides)*4*len(a)
        assert np.array_equal(p["matched"][:,Y != 8],p["different"][:,Y != 8])
        assert np.array_equal(p["slit"][:,CENTRE],p["matched"][:,CENTRE])
    assert (count,frames) == (120,4720)
    return digest.hexdigest()


if __name__ == "__main__":
    print(check())
