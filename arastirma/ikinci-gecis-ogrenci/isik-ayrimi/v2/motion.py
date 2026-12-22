"""Causal backward-flow collision detector, RGB in [0,1], MV in full pixels."""
import cv2
import numpy as np
from gate import address


def _filter(m):
    # A 5x5 component median tolerates up to 12 bad samples per component.
    # Do not erase thin rigid structures. Require two neighbours with the
    # same vector (within 1/32 px) to support a line or a corner, rather
    # than one coincident neighbour in a noisy field. Use in-bounds votes.
    # Beyond 1.5 px (two opposing 0.75 px errors), do not cross a motion edge.
    median = cv2.medianBlur(m, 5)
    agree = np.zeros(m.shape[:2], 'u1')
    for dy, dx in ((1, 0), (0, 1), (1, 1), (1, -1)):
        a = (slice(dy, None), slice(max(dx, 0), min(dx, 0) or None))
        b = (slice(None, -dy or None), slice(max(-dx, 0), min(-dx, 0) or None))
        delta = abs(m[a] - m[b])
        ok = np.maximum(delta[..., 0], delta[..., 1]) <= 1/32
        agree[a] += ok
        agree[b] += ok
    d = abs(m - median)
    return np.where(((agree >= 2) | (np.maximum(d[..., 0], d[..., 1]) > 1.5))[..., None], m, median)


def robust(x, mv):
    """Return fresh hit mask and denoised backward vectors, without age transport."""
    filtered = np.array(mv, dtype='f', copy=True)
    hit = np.zeros(x.shape[:3], bool)
    for t in range(1, len(x)):
        m = filtered[t] = _filter(filtered[t])
        y, u, ok = address(m)
        err = abs(x[t] - x[t-1, y, u]).max(-1)
        best = np.full(err.shape, np.inf, 'f')
        np.minimum.at(best, (y[ok], u[ok]), err[ok])
        # Strict winner: allow two 8-bit codes for rounding/quantization;
        # lighting and shading changes may therefore suppress detections.
        # In a 3x3 window require at least a line's worth of similar
        # evidence, limiting isolated chance matches on zooming surfaces.
        reliable = ok & (err <= 2/255)
        support = cv2.boxFilter(reliable.astype('u1'), -1, (3, 3), normalize=False,
                                borderType=cv2.BORDER_CONSTANT)
        w = reliable & (err == best[y, u]) & (support >= 3)
        # Stable raster order ties, implementable with two atomicMin passes.
        win = np.full(err.shape, err.size, 'i')
        np.minimum.at(win, (y[w], u[w]), np.flatnonzero(w).astype('i'))
        lose = ok & (err > best[y, u] + 8/255) & (win[y, u] < err.size)
        where = np.nonzero(lose)
        other = m.reshape(-1, 2)[win[y[where], u[where]]]
        # Allow a quarter-pixel margin on a 1 px step. Smaller differences
        # can make two samples compete merely through nearest rounding.
        hit[t][where] = abs(m[where] - other).max(-1) >= .75
    return hit, filtered
