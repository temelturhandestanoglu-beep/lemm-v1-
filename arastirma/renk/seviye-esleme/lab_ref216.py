"""Rejected research candidate. Never used by the mod.
2.1.16 tone and colour match (Ton ve renk eşleme): CPU reference of the GPU version in GoruntuKoruma.h (flag 2048).

It is sim.level_match V7 (presmooth 5, flatness .02-.06, 16 levels, prior 2) carried to full resolution the way the
shader does it, so the WARP test and the evaluation use the same numbers:

- statistics on the half-resolution frame: each sample is a 2x2 mean in linear light (edges repeat the last pixel),
  and each sample's value is the 5x5 mean of its half-resolution neighbourhood (10x10 pixels), so NR's own fine
  detail, zero-mean locally, cancels while its tone curve and colour shift stay;
- weight = flatness of the frame: 3x3 range of the half-resolution frame's OKLab L, full below .02; dark texture has a separate soft weight;
- sums: 16x16 samples (32x32 pixels) x 16 levels of the smoothed frame's OKLab L, each sample split linearly between
  the two nearest levels; fixed point (2^-20), as the shader's integer group sums;
- cells (2.1.16 temporal study, `zaman.py`): each tile's sums plus its eight neighbours' (edges repeat), then half the
  previous frame's cells at most, with a confidence test for sample count and colour agreement;
- each pixel reads the cells trilinearly at its own position and its own (unsmoothed) OKLab L; sparse cells are
  pulled toward no change by 8 pseudo-samples; apply in OKLab. Use the current pair to limit the edit, preserving texture.

Images: float32 sRGB-encoded RGB in [0, 1], shape (h, w, 3).
"""
import numpy as np

TILE = 32          # pixels (16 half-resolution samples)
BINS = 16
PRIOR = 8.0
SCALE = float(1 << 20)
M1 = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566],
               [.0883024619, .2817188376, .6299787005]], np.float32)
M2 = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099],
               [.0259040371, .7827717662, -.8086757660]], np.float32)
M2i = np.array([[1, .3963377774, .2158037573], [1, -.1055613458, -.0638541728], [1, -.0894841775, -1.2914855480]],
               np.float32)
M1i = np.array([[4.0767416621, -3.3077115913, .2309699292], [-1.2684380046, 2.6097574011, -.3413193965],
                [-.0041960863, -.7034186147, 1.7076147010]], np.float32)


def s2l(c):
    c = np.clip(c, 0, 1).astype(np.float32)
    return np.where(c <= .04045, c / np.float32(12.92), ((c + np.float32(.055)) / np.float32(1.055)) ** np.float32(2.4)).astype(np.float32)


def l2s(c):
    c = np.clip(c, 0, 1).astype(np.float32)
    return np.where(c <= .0031308, c * np.float32(12.92),
                    np.float32(1.055) * np.power(c, np.float32(1 / 2.4)) - np.float32(.055)).astype(np.float32)


def lab(lin):
    return (np.cbrt(np.maximum(lin @ M1.T, 0)) @ M2.T).astype(np.float32)


def unlab(L):
    return (((L @ M2i.T) ** 3) @ M1i.T).astype(np.float32)


def smooth(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return (u * u * (3 - 2 * u)).astype(np.float32)


def box5(x):
    """5x5 mean, the edge repeating (scipy uniform_filter mode='nearest'); numpy only, so the WARP test needs no scipy."""
    p = np.pad(x, ((2, 2), (2, 2), (0, 0)), mode='edge').astype(np.float64)
    h, w = x.shape[:2]
    acc = np.zeros((h, w, x.shape[2]), np.float64)
    for j in range(5):
        for i in range(5):
            acc += p[j:j + h, i:i + w]
    return (acc / 25).astype(np.float32)


def range3(x):
    """3x3 maximum minus minimum, the edge repeating."""
    p = np.pad(x, 1, mode='edge')
    h, w = x.shape
    stack = np.stack([p[j:j + h, i:i + w] for j in range(3) for i in range(3)])
    return stack.max(0) - stack.min(0)


def half(lin):
    """2x2 means in linear light; the last row/column repeats when the size is odd (the shader's clamp)."""
    h, w = lin.shape[:2]
    ys = np.minimum(np.arange(0, h, 2)[:, None] + np.array([0, 1]), h - 1)
    xs = np.minimum(np.arange(0, w, 2)[:, None] + np.array([0, 1]), w - 1)
    acc = np.zeros((len(ys), len(xs), lin.shape[2]), np.float32)
    for dy in range(2):
        for dx in range(2):
            acc += lin[ys[:, dy]][:, xs[:, dx]]
    return acc * np.float32(.25)


def match_weight(lh, rng):
    wpx = (1 - smooth(.02, .06, rng)).astype(np.float32)
    # Recover dark texture without using high-contrast edges as shadow measurements.
    dark = .25 * (1 - smooth(.19, .32, lh)) * (1 - smooth(.12, .24, rng))
    return np.maximum(wpx, dark)


def grid(f, a):
    """This frame's sums: (tiles_y, tiles_x, BINS, 4) float32 = (weight, dL, da, db), as the shader's Grid writes them."""
    h, w = f.shape[:2]
    hf, ha = half(s2l(f)), half(s2l(a))
    mf, ma = box5(hf), box5(ha)
    lh = lab(hf)[..., 0]
    rng = range3(lh)
    wpx = match_weight(lh, rng)
    Lf = lab(mf)
    d = (Lf - lab(ma)).astype(np.float32)
    lv = np.clip(Lf[..., 0], 0, 1) * np.float32(BINS) - np.float32(.5)
    b0 = np.floor(lv)
    t = (lv - b0).astype(np.float32)
    b0 = b0.astype(np.int64)
    hh, hw = lh.shape
    th, tw = (h + TILE - 1) // TILE, (w + TILE - 1) // TILE
    ty = np.repeat((np.arange(hh) // 16)[:, None], hw, 1)
    tx = np.repeat((np.arange(hw) // 16)[None, :], hh, 0)
    sums = np.zeros((th, tw, BINS, 4), np.int64)
    vals = np.concatenate([np.ones_like(d[..., :1]), d], -1)          # (hh, hw, 4)
    for db, wb in ((0, 1 - t), (1, t)):
        bb = np.clip(b0 + db, 0, BINS - 1)
        contrib = np.rint((wb * wpx).astype(np.float32)[..., None] * vals * np.float32(SCALE)).astype(np.int64)
        for c in range(4):
            np.add.at(sums, (ty, tx, bb, c), contrib[..., c])
    assert np.abs(sums).max() < 2 ** 31
    return (sums.astype(np.float64) / SCALE).astype(np.float32)


def cells(sums, previous=None):
    """The shader's Cells: 3x3 tile sums (the edge repeats), then a confidence-limited history."""
    th, tw = sums.shape[:2]
    acc = np.zeros_like(sums, dtype=np.float32)
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            ys = np.clip(np.arange(th) + j, 0, th - 1)
            xs = np.clip(np.arange(tw) + i, 0, tw - 1)
            acc += sums[ys][:, xs]
    if previous is None:
        return acc
    # A stale denominator must not sustain stale colour. Ignore unsupported levels, reject
    # inconsistent measurements, and bound the old sample count by the current one.
    w, old = acc[..., :1], previous[..., :1]
    mean = acc[..., 1:] / np.maximum(w, 1.)
    prior = previous[..., 1:] / np.maximum(old, 1.)
    delta = np.abs(mean - prior).max(-1, keepdims=True)
    trust = (np.sum(mean * prior, -1, keepdims=True) > 0) * (1 - smooth(.008, .032, delta)) * np.minimum(1., w / np.maximum(1., old))
    return (acc + previous * trust) / (1 + trust)


def correction(f, cells):
    """OKLab correction per pixel: the cells read at the pixel's position and its own OKLab L."""
    h, w = f.shape[:2]
    th, tw = cells.shape[:2]
    L = lab(s2l(f))[..., 0]
    yy, xx = np.mgrid[0:h, 0:w]
    fx = (xx + np.float32(.5)) / np.float32(TILE) - np.float32(.5)
    fy = (yy + np.float32(.5)) / np.float32(TILE) - np.float32(.5)
    x0, y0 = np.floor(fx).astype(np.int64), np.floor(fy).astype(np.int64)
    tx, ty = (fx - x0).astype(np.float32), (fy - y0).astype(np.float32)
    lv = np.clip(L, 0, 1) * np.float32(BINS) - np.float32(.5)
    l0 = np.floor(lv)
    tb = (lv - l0).astype(np.float32)
    l0 = l0.astype(np.int64)
    num = np.zeros((h, w, 3), np.float32)
    den = np.zeros((h, w), np.float32)
    for j, wy in ((0, 1 - ty), (1, ty)):
        for i, wx in ((0, 1 - tx), (1, tx)):
            qy, qx = np.clip(y0 + j, 0, th - 1), np.clip(x0 + i, 0, tw - 1)
            for k, wb in ((0, 1 - tb), (1, tb)):
                bb = np.clip(l0 + k, 0, BINS - 1)
                g = cells[qy, qx, bb]
                wt = (wx * wy * wb).astype(np.float32)
                num += wt[..., None] * g[..., 1:]
                den += wt * g[..., 0]
    return num / (den + np.float32(PRIOR))[..., None]


def apply(f, e, cells, strength=1.0):
    """The shader's step: NR's answer `e` (sRGB) moved by the correction in OKLab, back to sRGB."""
    c = lab(s2l(e)) + correction(f, cells) * np.float32(strength)
    candidate = l2s(np.maximum(unlab(c), 0))
    error = np.abs(f - e)
    # High-contrast contours and colour boundaries retain the NR detail there.
    # This pixel's current signed residual limits what nearby materials may contribute.
    y = f @ np.array([.2126, .7152, .0722], np.float32)
    edge = np.pad(y, 1, mode='edge')
    gradient = np.maximum.reduce([np.abs(y - edge[j:j+len(y), i:i+y.shape[1]])
                                  for j, i in ((0, 1), (1, 0), (2, 1), (1, 2))])
    protect = smooth(12./255, 32./255, gradient)[..., None]
    chosen = f + np.clip(candidate - f, -error, error)
    return chosen + (e - chosen) * protect


def level_match_gpu(f, a, strength=1.0, previous=None):
    """One frame. Returns the image; `previous`: the previous frame's cells (None: start again)."""
    return apply(f, a, cells(grid(f, a), previous), strength)


def level_match_sequence(pairs, strength=1.0):
    """Frames in order, each pair (frame, answer); the first starts the cells."""
    out, previous = [], None
    for f, a in pairs:
        previous = cells(grid(f, a), previous)
        out.append(apply(f, a, previous, strength))
    return out
