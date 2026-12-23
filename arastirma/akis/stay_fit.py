"""Research only, numpy: can the guide around a weapon or a subtitle be put right from its own neighbours?

The stay mask corrects the vectors of what stands still on the screen; XeFG's frames hardly change by it (stay_trial.py).
What the true motion would improve lies in the ring around it: ground whose vector was mixed with the weapon's. fit():
each half-size texel tries its own vector, none, and those of 16 places around, and takes another one only where the
picture of the frame before fits it clearly better. fill(): where nothing fits (ground just uncovered), the vector of the
most alike place around whose own vector does fit."""
import cv2
import numpy as np

STEPS = [(d*x, d*y) for d in (6, 13) for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (.7, -.7), (-.7, .7), (-.7, -.7))]


def half(picture):
    luma = picture.astype('f4') @ np.array([.2126, .7152, .0722], 'f4')
    return cv2.resize(luma, (picture.shape[1]//2, picture.shape[0]//2), interpolation=cv2.INTER_AREA)


def moved(a, dx, dy):
    dx, dy = int(round(dx)), int(round(dy))
    p = 56
    b = cv2.copyMakeBorder(a, p, p, p, p, cv2.BORDER_REPLICATE)
    return b[p+dy:p+dy+a.shape[0], p+dx:p+dx+a.shape[1]]


def cost(now, before, v, grid, gain=1.):
    d = np.abs(now-gain*cv2.remap(before, grid[0]+v[..., 0], grid[1]+v[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE))
    return cv2.GaussianBlur(d, (3, 3), .8)


def light(now, before, v, near=4., more=1.1):
    """How much brighter each part of the picture became since the frame before (a flash, a flickering lamp). Tiles of 32
    half-size texels, 64 places in each, the frame before moved by the guide: the means, and the middle one of 3x3 tiles. It
    counts only where clearly more of the 576 places around then look as they did a frame ago; else the light is the same."""
    h, w = now.shape
    n, m = (h+31)//32, (w+31)//32
    ys, xs = (np.arange(8*n, dtype='f4')+.5)*(h/n/8), (np.arange(8*m, dtype='f4')+.5)*(w/m/8)
    x, y = np.meshgrid(xs, ys)
    own = v[np.minimum(y.astype('i4'), h-1), np.minimum(x.astype('i4'), w-1)]
    at = lambda q, a, b: cv2.remap(q, (a-.5).astype('f4'), (b-.5).astype('f4'), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    a, b = at(now, x, y), at(before, x+own[..., 0], y+own[..., 1])
    tiles = lambda q: q.reshape(n, 8, m, 8).transpose(0, 2, 1, 3).reshape(n, m, 64)
    ta, tb = tiles(a), tiles(b)
    gain = np.clip((ta.sum(-1)+128)/(tb.sum(-1)+128), .4, 2.5)
    around = lambda q: np.concatenate([np.pad(q, ((1, 1), (1, 1))+((0, 0),)*(q.ndim-2), 'edge')[1+i:1+i+n, 1+j:1+j+m]
                                       for i in (-1, 0, 1) for j in (-1, 0, 1)], -1)
    gain = np.median(around(gain[..., None]), -1)
    na, nb = around(ta), around(tb)
    same, lit = (np.abs(na-nb) < near).sum(-1), (np.abs(na-gain[..., None]*nb) < near).sum(-1)
    gain = np.where(lit > more*same+8, gain, 1.).astype('f4')
    return cv2.resize(gain, (w, h), interpolation=cv2.INTER_LINEAR)


def steep(now):
    """How much the picture changes from one half-size texel to the next, over the 3x3 around each."""
    p = cv2.copyMakeBorder(now, 1, 1, 1, 1, cv2.BORDER_REPLICATE)
    x, y = np.abs(p[:, 1:]-p[:, :-1]), np.abs(p[1:]-p[:-1])
    x, y = x[:, :-1]+x[:, 1:], y[:-1]+y[1:]
    return (x[:-2]+x[1:-1]+x[2:]+y[:, :-2]+y[:, 1:-1]+y[:, 2:])/6


def whole(picture):
    return np.rint(picture.astype('f4') @ np.array([.2126, .7152, .0722], 'f4'))


def cross(now, before, v, grid, gain=1.):
    d = np.abs(now-gain*cv2.remap(before, grid[0]+v[..., 0], grid[1]+v[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE))
    return cv2.filter2D(d, -1, np.array([[0, .15, 0], [.15, .4, .15], [0, .15, 0]], 'f4'), borderType=cv2.BORDER_REPLICATE)


WIDE = [(d*x, d*y) for d in (26, 52) for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (.7, -.7), (-.7, .7), (-.7, -.7))]


def repair(pictures, flows, fill=False, share=.5, steps=3., bad=6., wide_too=False, far=(1., 1e9), turns=1, refine=(), truth=None, colour=0., pull=(1.5, .15), rings=(), most=40., trust=1e9, flash=False, own_too=0., slack=0., keep=0., far_last=False, apart=0.):
    """flows: previous minus current, full-size pixels. Returns the same for every frame.
    wide_too: asks 16 places farther off as well. far: such a vector counts only where it leaves less than this share of the
    own difference and at most this many steps. turns: the search again over what it has put right. refine: steps of a
    last search around the chosen vector, in half-size texels. truth: a bound, the true vector wherever the search looks at all.
    colour: in the fill, how much the alikeness asks the colour and not the brightness alone. pull: what a neighbour's own
    misfit and its distance cost there. rings: more of them. trust: a vector found by the search
    that leaves more steps than this is a chance match on ground just uncovered: the fill decides there. flash: differences are taken after light().
    own_too: a place's own vector stands for itself in the fill, at this much a step of its misfit.
    slack: this share of the slope around does not count as misfit there (a vector a fraction of a texel off, a zoom).
    keep: a pixel whose own vector leaves less than this keeps it unless the new one fits better.
    far_last: farther places are asked only where nothing close by fits.
    apart: the fill leaves a vector alone that is within this many pixels of the one it would give (a zoom, a turn)."""
    out = [np.array(flows[0], 'f4')]
    before = half(pictures[0])
    h, w = before.shape
    grid = np.meshgrid(np.arange(w, dtype='f4'), np.arange(h, dtype='f4'))
    for t in range(1, len(pictures)):
        now = half(pictures[t])
        full = np.asarray(flows[t], 'f4')
        v = cv2.resize(full, (w, h), interpolation=cv2.INTER_AREA)*.5
        gain = light(now, before, v) if flash else 1.
        own = cost(now, before, v, grid, gain)
        best, pick = own.copy(), v.copy()
        seen, taken = v, np.zeros((h, w), bool)
        for turn in range(turns):
            near = ([np.zeros_like(v)] if not turn else [])+[moved(seen, *s) for s in STEPS]
            for n, c in enumerate(near+[moved(seen, *s) for s in (WIDE if wide_too else [])]):
                e = cost(now, before, c, grid, gain)
                m = e < best
                if n == len(near):
                    found = best < bad if far_last else np.zeros((h, w), bool)
                if n >= len(near):
                    m &= (e < far[0]*own) & (e <= far[1]) & ~found
                best[m] = e[m]
                pick[m] = c[m]
            for step in (refine or ()) if turn == turns-1 else ():
                base = pick.copy()
                for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                    c = base+np.array((step*x, step*y), 'f4')
                    e = cost(now, before, c, grid, gain)
                    m = e < best-.25
                    best[m] = e[m]
                    pick[m] = c[m]
            taken = (best < share*own) & (own-best >= steps) & (best <= trust)
            seen = np.where(taken[..., None], pick, v)
        take = taken
        v2 = seen
        if truth is not None:
            take = own >= steps
            v2 = np.where(take[..., None], cv2.resize(np.asarray(truth[t], 'f4'), (w, h), interpolation=cv2.INTER_AREA)*.5, v)
            best = np.where(take, 0, best)
        if fill and truth is None:
            left = np.where(take, best, own)
            if slack:
                left = np.maximum(left-slack*steep(now), 0)
            lost = left >= bad
            score = own_too*left if own_too else np.full((h, w), 1e9, 'f4')
            near = v2.copy()
            tint = cv2.blur(cv2.resize(pictures[t], (w, h), interpolation=cv2.INTER_AREA).astype('f4'), (3, 3)) if colour else None
            for s in STEPS+[(20, 0), (-20, 0), (0, 20), (0, -20)]+[(r*x, r*y) for r in rings for x, y in
                     ((1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (.7, -.7), (-.7, .7), (-.7, -.7))]:
                e, l, c = moved(left, *s), moved(now, *s), moved(v2, *s)
                q = np.abs(cv2.blur(l, (3, 3))-cv2.blur(now, (3, 3)))
                if colour:
                    q = (1-colour)*q+colour*np.abs(np.dstack([moved(tint[..., i], *s) for i in range(3)])-tint).mean(-1)
                q = q+pull[0]*e+pull[1]*np.hypot(*s)
                q[e >= bad] = 1e9
                m = q < score
                score[m] = q[m]
                near[m] = c[m]
            use = lost & (score < most) & ((near != v2).any(-1) if own_too else True) & (2*np.linalg.norm(near-v2, axis=-1) >= apart)
            v2 = np.where(use[..., None], near, v2)
            take |= use
        big = cv2.resize(take.astype('u1'), (full.shape[1], full.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        new = 2*cv2.resize(v2.astype('f4'), (full.shape[1], full.shape[0]), interpolation=cv2.INTER_NEAREST)
        # Of a texel's four pixels only those take it that it fits better than their own.
        wide = np.meshgrid(np.arange(full.shape[1], dtype='f4'), np.arange(full.shape[0], dtype='f4'))
        big_gain = cv2.resize(gain, (full.shape[1], full.shape[0]), interpolation=cv2.INTER_LINEAR) if flash else 1.
        a, b = (cross(whole(pictures[t]), whole(pictures[t-1]), q, wide, big_gain) for q in (full, new))
        big &= (b < a) | ((np.minimum(a, b) >= bad) & (a >= keep))
        out.append(np.where(big[..., None], new, full))
        before = now
    return np.array(out, 'f4')


# What the product's D3D12 pass does (OptiScaler/dlssnr/amd/GuideRepair.h), and what it did in the first version.
FIRST = dict(fill=True)
PRODUCT = dict(fill=True, wide_too=True, far=(.35, 4.), far_last=True, steps=2., bad=2., flash=True, colour=1., rings=(28, 40),
               pull=(3., .1), own_too=3., apart=1.5)
