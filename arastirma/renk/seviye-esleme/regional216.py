"""CPU reference for a guarded regional shift. Integer SDR codes, no resampling.
Offline research only. The 27 mask entries describe candidate directions, never previous colours.
"""
import numpy as np

# Double precision matters for changes of less than 0.001 in one-code steps.
_M1 = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566],
                [.0883024619, .2817188376, .6299787005]])
_M2 = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099],
                [.0259040371, .7827717662, -.8086757660]])

# Signed RGB, opponents and Rec.709 code luma. Keep every comparison integral.
P = np.array(((1, 0, 0), (0, 1, 0), (0, 0, 1), (1, -1, 0), (0, 1, -1),
              (1, 0, -1), (2126, 7152, 722)), np.int32).T
UNITS = np.array((1, 1, 1, 1, 1, 1, 10000), np.int32)
ID = np.arange(27, dtype=np.int32)
DIRECTION = (ID[:, None] // np.array([1, 3, 9], np.int32)) % 3 - 1
CODES = np.array([1, 3, 9], np.int32)
STILL = 13


def propose(f, a, bits, strength):
    unit = 1 << (bits - 8)
    power = int(np.clip(strength, 0, 1) * 1024 + .5)
    amount = (unit * power + 512) // 1024
    d = f.astype(np.int16) - a.astype(np.int16)
    # Insist on a clear difference. One-code NR grain over a neutral surface is not a bias.
    magnitude = abs(d)
    significant = (magnitude >= 3*unit) & (2*magnitude >= magnitude.max(-1, keepdims=True) + unit)
    key = (np.where(significant, np.sign(d), 0) @ CODES + STILL).astype(np.uint8)
    return key, amount


def lab(code, bits):
    p = code.astype(np.float64) / ((1 << bits) - 1)
    linear = np.where(p <= .04045, p / 12.92, ((p + .055) / 1.055)**2.4)
    return np.cbrt(linear @ _M1.T) @ _M2.T


def _error_test(f, a, delta, bits):
    """Veto when lightness or chromatic error increases. Only neutral triples can tie."""
    b = a + delta
    source = lab(f, bits)
    before, after = lab(a, bits) - source, lab(b, bits) - source
    l = np.abs(before[..., 0]) - np.abs(after[..., 0])
    c = np.linalg.norm(before[..., 1:], axis=-1) - np.linalg.norm(after[..., 1:], axis=-1)
    mono = np.all((f[..., :1] == f) & (a[..., :1] == a) & (b[..., :1] == b), axis=-1)
    return (l < 1e-5) | ((c < 1e-6) & ~mono)


def certify(f, a, key, amount, bits):
    """All eight neighbours, including diagonals and boundaries between GPU tiles.
    Each endpoint is checked even if its neighbour's direction is later disabled.
    """
    h, w = key.shape
    bad = np.zeros(27, dtype=bool)
    bad[STILL] = True
    direction = DIRECTION @ P * amount
    floor = UNITS * (12 << (bits - 8))
    for row in range(0, h, 64):
        end = min(h, row + 64)
        ids = key[row:end]
        step = direction[ids]
        drift = (f[row:end].astype(np.int32) - a[row:end]) @ P
        bad[ids[np.any(np.sign(step)*drift < np.abs(step), axis=-1)]] = True
        indices = ~bad[ids]
        if indices.any():
            active = ids[indices]
            bad[active[_error_test(f[row:end][indices], a[row:end][indices],
                                   DIRECTION[active]*amount, bits)]] = True
        if bad.all():
            break
        for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
            left, right, stop = max(0, -dx), w-max(0, dx), min(end, h-dy)
            if right <= left or stop <= row:
                continue
            start_ids = key[row:stop, left:right]
            end_ids = key[row+dy:stop+dy, left+dx:right+dx]
            yi, xi = np.nonzero(start_ids != end_ids)
            if not len(yi):
                continue
            yi += row
            xi += left
            yj, xj = yi+dy, xi+dx
            prev = a[np.clip(yi-dy, 0, h-1), np.clip(xi-dx, 0, w-1)].astype(np.int32)
            post = a[np.clip(yj+dy, 0, h-1), np.clip(xj+dx, 0, w-1)].astype(np.int32)
            center = a[yi, xi].astype(np.int32)
            other = a[yj, xj].astype(np.int32)
            edge = (center-other) @ P
            excess = (f[yi, xi].astype(np.int32)-f[yj, xj]) @ P - edge
            pre = (prev-center) @ P
            nxt = (other-post) @ P
            # A stronger step cannot flatten a change of slope. It must already be a local
            # maximum (or minimum) on that line. Opposite adjustments only reinforce it.
            high = (edge >= floor) & (edge > pre) & (edge > nxt)
            low = (edge <= -floor) & (edge < pre) & (edge < nxt)
            u, v = key[yi, xi], key[yj, xj]
            l, r = direction[u], -direction[v]
            high &= excess >= np.maximum(l, 0) + np.maximum(r, 0)
            low &= excess <= np.minimum(l, 0) + np.minimum(r, 0)
            for move, label in ((l, u), (r, v)):
                unsafe = ((move > 0) & ~high) | ((move < 0) & ~low)
                bad[label[np.any(unsafe, axis=-1)]] = True
    return ~bad


def contrast_losses(a, b, bits):
    """Count L or ab losses at each endpoint. Inspect the full result after all vetoes.
    A veto applies to the whole direction. Removing one can expose another.
    """
    h, w = a.shape[:2]
    changed = np.any(a != b, axis=-1)
    failed = np.zeros((h, w), bool)
    total_l = total_c = 0
    for row in range(0, h, 64):
        end = min(h, row + 65)
        if not changed[row:end].any():
            continue
        before, after = lab(a[row:end], bits), lab(b[row:end], bits)
        for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
            x0, x1 = max(0, -dx), w-max(0, dx)
            stop = min(64, end-row-dy)
            if stop <= 0 or x0 >= x1:
                continue
            i = slice(0, stop), slice(x0, x1)
            j = slice(dy, stop+dy), slice(x0+dx, x1+dx)
            old, new = before[i] - before[j], after[i] - after[j]
            l0, l1 = old[..., 0], new[..., 0]
            damp_l = ((l0 > 0) & (l1 < l0 - 1e-12)) | ((l0 < 0) & (l1 > l0 + 1e-12))
            c0, c1 = old[..., 1:], new[..., 1:]
            damp_c = (np.linalg.norm(c1, axis=-1) + 1e-12 < np.linalg.norm(c0, axis=-1))
            damp_c |= np.sum(c0*c1, axis=-1) < -1e-12
            total_l += np.count_nonzero(damp_l)
            total_c += np.count_nonzero(damp_c)
            bad = damp_l | damp_c
            failed[row:end][i] |= bad
            failed[row:end][j] |= bad
    return failed, total_l, total_c


def translated(a, key, amount, allowed):
    lut = (DIRECTION * (amount * allowed[:, None])).astype(np.int16)
    return (a.astype(np.int16) + lut[key]).astype(a.dtype)


def apply(f, a, bits=8, strength=1., rejected=None):
    if (bits not in (8, 10) or f.shape != a.shape or a.ndim != 3 or a.shape[-1] != 3 or not a.size
            or not np.isfinite(strength) or not 0 <= strength <= 1):
        raise ValueError('expected two equally sized RGB8 or RGB10 arrays and strength in [0,1]')
    if any(x.dtype.kind not in 'ui' or int(x.min()) < 0 or int(x.max()) >= 1 << bits for x in (f, a)):
        raise ValueError('invalid integer SDR codes')
    if rejected is not None and (rejected.dtype != bool or rejected.shape != (27,)):
        raise ValueError('invalid direction history')
    key, amount = propose(f, a, bits, strength)
    if not amount or not np.any(key != STILL):
        return a.copy()
    allowed = certify(f, a, key, amount, bits)
    if rejected is not None:
        allowed &= ~rejected
    while True:
        if not allowed[key].any():
            b = a.copy()
            break
        b = translated(a, key, amount, allowed)
        failed, _, _ = contrast_losses(a, b, bits)
        if not failed.any():
            break
        veto = np.unique(key[failed])
        if not allowed[veto].any():
            raise RuntimeError('contrast loss on unmodified pixels')
        allowed[veto] = False
    if rejected is not None:
        # Monotone retirement. No old colour is blended into the next frame.
        rejected |= ~allowed
    return b


def preflight(frames, bits=8, strength=1.):
    """Compute one stable veto mask for a recorded shot. frames() must replay the
    same pairs each time. A live renderer cannot look ahead this way. Any subset
    preserves the integer checks. Perceptual checks must run again after a veto.
    """
    rejected = np.zeros(27, bool)
    # Only 26 nonzero directions can be retired, plus the initial neutral flag.
    for _ in range(29):
        old = rejected.copy()
        for f, a in frames():
            apply(f, a, bits, strength, rejected)
        if np.array_equal(old, rejected):
            return rejected
    raise RuntimeError('non-monotone direction history')
