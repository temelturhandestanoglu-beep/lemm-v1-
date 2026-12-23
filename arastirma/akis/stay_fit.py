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


def cost(now, before, v, grid):
    d = cv2.absdiff(now, cv2.remap(before, grid[0]+v[..., 0], grid[1]+v[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE))
    return cv2.GaussianBlur(d, (3, 3), .8)


def whole(picture):
    return np.rint(picture.astype('f4') @ np.array([.2126, .7152, .0722], 'f4'))


def cross(now, before, v, grid):
    d = np.abs(now-cv2.remap(before, grid[0]+v[..., 0], grid[1]+v[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE))
    return cv2.filter2D(d, -1, np.array([[0, .15, 0], [.15, .4, .15], [0, .15, 0]], 'f4'), borderType=cv2.BORDER_REPLICATE)


WIDE = [(d*x, d*y) for d in (26, 52) for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (.7, -.7), (-.7, .7), (-.7, -.7))]


def repair(pictures, flows, fill=False, share=.5, steps=3., bad=6., wide_too=False, far=(1., 1e9), turns=1, refine=(), truth=None):
    """flows: previous minus current, full-size pixels. Returns the same for every frame.
    wide_too: asks 16 places farther off as well. far: such a vector counts only where it leaves less than this share of the
    own difference and at most this many steps. turns: the search again over what it has put right. refine: steps of a
    last search around the chosen vector, in half-size texels. truth: a bound, the true vector wherever the search looks at all."""
    out = [np.array(flows[0], 'f4')]
    before = half(pictures[0])
    h, w = before.shape
    grid = np.meshgrid(np.arange(w, dtype='f4'), np.arange(h, dtype='f4'))
    for t in range(1, len(pictures)):
        now = half(pictures[t])
        full = np.asarray(flows[t], 'f4')
        v = cv2.resize(full, (w, h), interpolation=cv2.INTER_AREA)*.5
        own = cost(now, before, v, grid)
        best, pick = own.copy(), v.copy()
        seen, taken = v, np.zeros((h, w), bool)
        for turn in range(turns):
            near = ([np.zeros_like(v)] if not turn else [])+[moved(seen, *s) for s in STEPS]
            for n, c in enumerate(near+[moved(seen, *s) for s in (WIDE if wide_too else [])]):
                e = cost(now, before, c, grid)
                m = e < best
                if n >= len(near):
                    m &= (e < far[0]*own) & (e <= far[1])
                best[m] = e[m]
                pick[m] = c[m]
            for step in (refine or ()) if turn == turns-1 else ():
                base = pick.copy()
                for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                    c = base+np.array((step*x, step*y), 'f4')
                    e = cost(now, before, c, grid)
                    m = e < best-.25
                    best[m] = e[m]
                    pick[m] = c[m]
            taken = (best < share*own) & (own-best >= steps)
            seen = np.where(taken[..., None], pick, v)
        take = taken
        v2 = seen
        if truth is not None:
            take = own >= steps
            v2 = np.where(take[..., None], cv2.resize(np.asarray(truth[t], 'f4'), (w, h), interpolation=cv2.INTER_AREA)*.5, v)
            best = np.where(take, 0, best)
        if fill and truth is None:
            left = np.where(take, best, own)
            lost = left >= bad
            score = np.full((h, w), 1e9, 'f4')
            near = v2.copy()
            for s in STEPS+[(20, 0), (-20, 0), (0, 20), (0, -20)]:
                e, l, c = moved(left, *s), moved(now, *s), moved(v2, *s)
                q = np.abs(cv2.blur(l, (3, 3))-cv2.blur(now, (3, 3)))+1.5*e+.15*np.hypot(*s)
                q[e >= bad] = 1e9
                m = q < score
                score[m] = q[m]
                near[m] = c[m]
            use = lost & (score < 40)
            v2 = np.where(use[..., None], near, v2)
            take |= use
        big = cv2.resize(take.astype('u1'), (full.shape[1], full.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        new = 2*cv2.resize(v2.astype('f4'), (full.shape[1], full.shape[0]), interpolation=cv2.INTER_NEAREST)
        # Of a texel's four pixels only those take it that it fits better than their own.
        wide = np.meshgrid(np.arange(full.shape[1], dtype='f4'), np.arange(full.shape[0], dtype='f4'))
        a, b = (cross(whole(pictures[t]), whole(pictures[t-1]), q, wide) for q in (full, new))
        big &= (b < a) | (np.minimum(a, b) >= bad)
        out.append(np.where(big[..., None], new, full))
        before = now
    return np.array(out, 'f4')
