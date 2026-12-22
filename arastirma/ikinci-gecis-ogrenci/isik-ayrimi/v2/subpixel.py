"""Exploratory RGB-guided repair of backward motion. No labels or future frames."""
import cv2
import numpy as np
from gate import address


def _max(v):
    return np.maximum(abs(v[..., 0]), abs(v[..., 1]))


def _repair(x, prev, raw):
    # A 5x5 neighbourhood covers the interpolation footprint of a half-size
    # guide. Denoise coherent regions before selecting integer correspondences.
    k = np.ones((5, 5), 'u1')
    span = _max(cv2.dilate(raw, k) - cv2.erode(raw, k))
    mean = cv2.blur(raw, (5, 5))
    # Preserve a locally integer field, including narrow coherent edges.
    integral = cv2.dilate(_max(raw-np.rint(raw)), k) <= 1/32
    smooth = span <= 1.5  # largest possible spread for +/-0.75 px jitter
    v = np.where((smooth & ~integral)[..., None], mean, raw)
    y, u, ok = address(v)
    err = np.max(abs(x - prev[y, u]), axis=-1)
    # Anchors need a photometrically plausible previous sample. Prefer
    # near-integer, locally consistent motion to blended silhouette samples.
    grid = np.rint(v)
    trusted = ok & (err <= 2/255)
    penalty = _max(v-grid) + _max(cv2.blur(raw, (3, 3))-grid)
    confidence = trusted / (1 + 8*penalty)**2
    h, w = x.shape[:2]
    # Very small local spans need neither edge repair nor a copied vector.
    row, col = np.nonzero(~integral & (span >= .5) & (~smooth | (~trusted & ok)))
    if not len(row):
        return v
    centre = x[row, col]
    best = confidence[row, col].copy()
    winner = grid[row, col].copy()
    # Test near and far samples on the same colour side of the edge.
    # The centre wins ties. Colour cutoff 1/3 allows texture variation;
    # four pixels cost a factor 1.5. The confidence penalty halves its
    # square root at 1/8 px of combined disagreement.
    for r in (1, 2, 4):
        for dy, dx in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1)):
            j, i = np.clip(row+dy*r, 0, h-1), np.clip(col+dx*r, 0, w-1)
            dc = np.max(abs(x[j, i]-centre), axis=-1)
            score = confidence[j, i] * np.maximum(0, 1-3*dc) / (1+.125*r)
            take = score > best
            winner[take] = grid[j[take], i[take]]
            best[take] = score[take]
    v[row, col] = np.where((best>0)[:,None], winner, v[row,col])
    return v


def recover(x, mv):
    """Same output contract as motion.robust, with RGB-guided correspondence."""
    filt = np.array(mv, 'f', copy=True)
    hit = np.zeros(x.shape[:3], bool)
    for t in range(1, len(x)):
        m = filt[t] = _repair(x[t], x[t-1], filt[t])
        y, u, ok = address(m)
        err = np.max(abs(x[t] - x[t-1, y, u]), axis=-1)
        best = np.full(err.shape, np.inf, 'f')
        np.minimum.at(best, (y[ok], u[ok]), err[ok])
        # Stronger guard than for propagation: require agreement to a single
        # code value to reduce coincidental matches in textured regions.
        plausible = ok & (err <= 1/255)
        support = cv2.boxFilter(plausible.astype('u1'), -1, (3,3), normalize=False,
                                borderType=cv2.BORDER_CONSTANT)
        wins = plausible & (err == best[y,u]) & (support >= 3)
        # Reject a rounded address collision on one continuously zooming
        # surface: raw vectors indistinguishable within 1/8 pixel.
        win = np.full(err.shape,err.size,'i')
        np.minimum.at(win,(y[wins],u[wins]),np.flatnonzero(wins).astype('i'))
        at = np.nonzero(ok & (win[y,u] < err.size) & (err > best[y,u] + 8/255))
        other = mv[t].reshape(-1,2)[win[y[at],u[at]]]
        hit[t][at] = _max(mv[t][at]-other) > .125
    return hit, filt
