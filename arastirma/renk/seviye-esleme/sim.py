"""2.1.16 colour work: NR simulator, CPU replicas of the 2.1.15 guard, the LemmySDR meter and candidate corrections.

All images are float32 sRGB-encoded RGB in [0,1], shape (h, w, 3).
"""
import numpy as np
from scipy.ndimage import gaussian_filter, uniform_filter, maximum_filter, minimum_filter

LUMA = np.array([.2126, .7152, .0722], np.float32)


def s2l(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4).astype(np.float32)


def l2s(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - .055).astype(np.float32)


M1 = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566],
               [.0883024619, .2817188376, .6299787005]], np.float32)
M2 = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099],
               [.0259040371, .7827717662, -.8086757660]], np.float32)
M2i = np.array([[1, .3963377774, .2158037573], [1, -.1055613458, -.0638541728], [1, -.0894841775, -1.2914855480]],
               np.float32)
M1i = np.array([[4.0767416621, -3.3077115913, .2309699292], [-1.2684380046, 2.6097574011, -.3413193965],
                [-.0041960863, -.7034186147, 1.7076147010]], np.float32)


def lab(lin):
    return np.cbrt(np.maximum(lin @ M1.T, 0)) @ M2.T


def unlab(L):
    return ((L @ M2i.T) ** 3) @ M1i.T


def y255(rgb):
    return np.clip(rgb, 0, 1) @ LUMA * 255


def smooth(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def ign(h, w):
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    return np.modf(52.9829189 * np.modf(.06711056 * x + .00583715 * y)[0])[0].astype(np.float32)


# ---------------------------------------------------------------- content

def raise_black(img, floor=24):
    """A hazy outdoor look: the game's black sits at `floor` codes (the logged WaW scenes sit at 23-25)."""
    return (floor / 255 + (1 - floor / 255) * img).astype(np.float32)


# ---------------------------------------------------------------- NR model

def nr_model(src, seed=0, toe=8.0, toe_width=8.0, hi_mean=-10.0, hi_spread=18.0, mid=0.5, sat=1.10, hue_deg=4.0,
             detail=0.6, region=2.0):
    """Synthetic NR answer calibrated against the 18 Dec World at War LemmySDR rows.

    Tone (sRGB luma codes): the game's own black floor is pushed down by `toe` codes, fading over `toe_width` codes
    above it; highlights (>= ~170) move by `hi_mean` +- `hi_spread` codes, varying slowly across the frame (the logged
    bright band went from -30 to +9 between scenes); mid tones gain `mid`; a low-frequency regional field of
    +-`region` codes. Colour: saturation x`sat` and a `hue_deg` rotation in OKLab at constant luma. Detail: local
    contrast (unsharp, radius 2) of strength `detail`, the wanted NR effect that a guard must keep.
    """
    rng = np.random.default_rng(seed)
    h, w = src.shape[:2]
    y = y255(src)
    floor = np.percentile(y, .1)
    def field(sigma):
        f = gaussian_filter(rng.standard_normal((h, w)).astype(np.float32), sigma)
        return np.clip(f / (f.std() + 1e-9), -1, 1)
    f1, f2 = field(min(h, w) / 6), field(min(h, w) / 8)
    toe_term = -toe * np.clip(1 - (y - floor) / toe_width, 0, 1) ** 1.5
    hi_term = (hi_mean + hi_spread * f1) * smooth(170, 235, y)
    mid_term = mid * smooth(32, 64, y) * (1 - smooth(170, 235, y))
    shift = toe_term + hi_term + mid_term + region * f2 * smooth(0, 12, y - floor)
    lin = s2l(src)
    def set_luma(lin, target_codes):
        ylin = lin @ LUMA
        tlin = s2l(np.repeat((np.clip(target_codes, 0, 255) / 255)[..., None], 3, -1))[..., 0]
        g = np.where(ylin > 1e-7, tlin / np.maximum(ylin, 1e-7), 0)[..., None]
        return np.where(ylin[..., None] > 1e-7, lin * g, tlin[..., None])
    target = y + shift
    # Colour at constant luma, then the tone change
    L = lab(lin)
    c, s = np.cos(np.radians(hue_deg)), np.sin(np.radians(hue_deg))
    a, b = L[..., 1] * sat, L[..., 2] * sat
    L[..., 1], L[..., 2] = a * c - b * s, a * s + b * c
    col = np.clip(unlab(L), 0, 1)
    out = l2s(np.clip(set_luma(col, target), 0, 1))
    # Detail (NR's local contrast)
    blur = gaussian_filter(out, (2, 2, 0))
    out = np.clip(out + detail * (out - blur), 0, 1)
    return out.astype(np.float32)


# ---------------------------------------------------------------- 2.1.15 guard replica (SDR RGB8, scene path)

def guard215(f, a, adaptive_black=True, light_colour=True, halo=True, dither=True):
    """GoruntuKoruma Apply for flags 128 (spatial part only; ReduceHalo is not replicated), 512, 1024, 2.
    Tone/colour fidelity, HUD and temporal history off. Single frame. RGB8 final (finalRGB true)."""
    h, w = f.shape[:2]
    e = a.copy()
    y = f @ LUMA
    if halo:
        p = np.pad(y, 2, mode='edge')
        lo = minimum_filter(p, 5)[2:-2, 2:-2]
        hi = maximum_filter(p, 5)[2:-2, 2:-2]
        z = e @ LUMA
        excess = z - np.clip(z, lo - 3 / 255, hi + 3 / 255)
        corr = -smooth(.08, .20, hi - lo) * np.clip(excess * .5, -.5 / 255, .5 / 255)
        e = np.clip(e + corr[..., None], 0, 1)
    if adaptive_black or light_colour:
        avgF = uniform_filter(f, (3, 3, 1), mode='nearest')
        avgA = uniform_filter(a, (3, 3, 1), mode='nearest')
        lo3 = minimum_filter(f, (3, 3, 1), mode='nearest')
        hi3 = maximum_filter(f, (3, 3, 1), mode='nearest')
        span = (hi3 - lo3).max(-1)
        uniformity = 1 - smooth(12 / 255, 36 / 255, span)
        z = e @ LUMA
        drift = (avgF - avgA) @ LUMA
        delta = y - z
        detail_floor = np.full_like(y, 2 / 255)
        cap = np.zeros_like(y)
        if adaptive_black:
            strong = np.clip((np.abs(drift) - 12 / 255) * (255 / 10), 0, 1)
            base_cap = (1 - smooth(18 / 255, 60 / 255, np.minimum(y, z + 18 / 255))) * 5 / 255
            strong_cap = (1 - smooth(18 / 255, 60 / 255, np.minimum(y, avgA @ LUMA + 18 / 255))) * 5 / 255
            cap = base_cap + (strong_cap - base_cap) * uniformity * strong
            detail_floor = detail_floor + np.where(y < 60 / 255, strong * 2 / 255, 0)
        if light_colour:
            pos = delta > 0
            add = smooth(155 / 255, 210 / 255, y) * 10 / 255
            extra = smooth(192 / 255, 224 / 255, y) * np.clip((drift - 24 / 255) * .5, 0, 16 / 255)
            cap = np.where(pos, np.minimum(26 / 255, cap + add + extra), cap)
        support = uniformity * (1 - smooth(detail_floor, 7 / 255, np.abs((f - a) @ LUMA - drift)))
        stepY = np.sign(delta) * np.minimum(np.minimum(np.abs(delta), np.maximum(0, np.sign(delta) * drift - .5 / 255))
                                            * .72, cap) * support
        down = e.min(-1)
        up = 1 - e.max(-1)
        shift = np.clip(stepY, -down, up)
        e = np.clip(e + (np.round(shift * 255) / 255)[..., None], 0, 1)
        # Light colour chroma recovery (simplified: the RGB8 lattice search is skipped; the move itself is kept)
        if light_colour:
            yy = y[..., None]
            src = f - yy
            now = e - (e @ LUMA)[..., None]
            localF = avgF - (avgF @ LUMA)[..., None]
            localA = avgA - (avgA @ LUMA)[..., None]
            ln = lambda v: np.linalg.norm(v, axis=-1)
            loss = np.minimum(ln(src) - ln(now), ln(localF) - ln(localA))
            agree = (src * now).sum(-1) / np.maximum(ln(src) * ln(now), 1e-6)
            gain = uniformity * smooth(.88, .98, agree) * smooth(18 / 255, 48 / 255, y)
            t = smooth(64 / 255, 80 / 255, y)[..., None]
            direction = now + (src - now - now) * t
            d = direction / np.maximum(ln(direction), 1e-5)[..., None] * (np.minimum(7 / 255, .55 * np.maximum(0, loss - 1 / 255)) * gain)[..., None]
            room = np.maximum(0, np.where(d >= 0, 1 - e, e)) / np.maximum(np.abs(d), 1e-6)
            move = d * np.minimum(1, room.min(-1))[..., None]
            e = np.clip(e + move, 0, 1)
    if dither:
        e = e + (ign(h, w)[..., None] - .5) / 255
    return np.clip(e, 0, 1).astype(np.float32)


# ---------------------------------------------------------------- old tone/colour fidelity (flags & 1)

def fidelity(f, a, tone=1.0, colour=1.0, bs=16, sigma=.1):
    lf, la = lab(s2l(f)), lab(s2l(a))
    h, w = f.shape[:2]
    bh, bw = (h + bs - 1) // bs, (w + bs - 1) // bs
    def blocks(x):
        p = np.zeros((bh * bs, bw * bs) + x.shape[2:], np.float32)
        n = np.zeros((bh * bs, bw * bs), np.float32)
        p[:h, :w] = x
        n[:h, :w] = 1
        s = p.reshape(bh, bs, bw, bs, -1).sum((1, 3))
        c = n.reshape(bh, bs, bw, bs).sum((1, 3))
        return s / np.maximum(c, 1)[..., None]
    bf, ba = blocks(lf), blocks(la)
    yy, xx = np.mgrid[0:h, 0:w]
    fx, fy = (xx + .5) / bs - .5, (yy + .5) / bs - .5
    x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = fx - x0, fy - y0
    acc = np.zeros((h, w, 3), np.float32)
    ws = np.zeros((h, w), np.float32)
    for dy, wy in ((0, 1 - ty), (1, ty)):
        for dx, wx in ((0, 1 - tx), (1, tx)):
            bx, by = np.clip(x0 + dx, 0, bw - 1), np.clip(y0 + dy, 0, bh - 1)
            g = bf[by, bx]
            wgt = wx * wy * (np.exp(-(lf[..., 0] - g[..., 0]) ** 2 / (2 * sigma * sigma)) + 1e-3)
            acc += wgt[..., None] * (g - ba[by, bx])
            ws += wgt
    d = acc / ws[..., None]
    out = la + d * np.array([tone, colour, colour], np.float32)
    return l2s(np.maximum(unlab(out), 0))


# ---------------------------------------------------------------- LemmySDR meter replica

def meter(src, out, grid=(256, 144), seed=0):
    """PassiveSdr.h Meter: one random sample per grid cell; returns the same fields as the log row."""
    h, w = src.shape[:2]
    gx, gy = grid
    rng = np.random.default_rng(seed)
    xs = (np.arange(gx)[None, :] * w // gx) + rng.integers(0, max(w // gx, 1), (gy, gx))
    ys = (np.arange(gy)[:, None] * h // gy) + rng.integers(0, max(h // gy, 1), (gy, gx))
    xs, ys = np.clip(xs, 0, w - 1).ravel(), np.clip(ys, 0, h - 1).ravel()
    ysrc = y255(src)
    pad = np.pad(ysrc, 2, mode='edge')
    lo = minimum_filter(pad, 5)[2:-2, 2:-2][ys, xs]
    hi = maximum_filter(pad, 5)[2:-2, 2:-2][ys, xs]
    sy = ysrc[ys, xs]
    base = lab(s2l(src[ys, xs]))
    left = np.maximum(xs - 1, 0)
    res = {}
    for name, img in (('in', src), ('nr_or_out', out)):
        v = img[ys, xs]
        yv = y255(v)
        lv = lab(s2l(v))
        c = np.hypot(lv[:, 1], lv[:, 2])
        c0 = np.hypot(base[:, 1], base[:, 2])
        hist = np.bincount(np.round(yv).astype(int).clip(0, 255), minlength=256)
        cdf = np.cumsum(hist)
        n = len(yv)
        p01 = int(np.searchsorted(cdf, max(1, np.ceil(n * .001))))
        p1 = int(np.searchsorted(cdf, max(1, np.ceil(n * .01))))
        dE = np.linalg.norm(lv - base, axis=-1).mean()
        m = (c > .03) & (c0 > .03)
        ang = np.abs(np.degrees(np.arctan2(base[:, 1] * lv[:, 2] - base[:, 2] * lv[:, 1],
                                           base[:, 1] * lv[:, 1] + base[:, 2] * lv[:, 2])))
        dark = sy <= 32
        bright = sy >= 192
        midm = ~dark & ~bright
        edge = hi - lo > 40
        exc = np.maximum(0, np.maximum(lo - yv, yv - hi))
        ramp = (hi - lo > .5) & (hi - lo < 8)
        yl = y255(img[ys, left])
        step1 = (np.abs(np.round(yv) - np.round(yl)) == 1)
        res[name] = dict(p01=p01, p1=p1, Y=yv.mean(), C=c.mean(), dE=dE, hue=ang[m].mean() if m.any() else -1,
                         dark=yv[dark].mean() if dark.any() else -1, darkN=int(dark.sum()),
                         mid=yv[midm].mean() if midm.any() else -1, bright=yv[bright].mean() if bright.any() else -1,
                         brightN=int(bright.sum()), excess=exc[edge].mean() if edge.any() else -1,
                         step1=step1[ramp].mean() if ramp.any() else -1)
    return res['in'], res['nr_or_out']


def detail_kept(src, nr, out, r=2.0):
    """Share of NR's own fine detail (its high-pass change against the source) that survives in `out`."""
    def hp(x):
        l = lab(s2l(x))[..., 0]
        return l - gaussian_filter(l, r)
    dn = hp(nr) - hp(src)
    do = hp(out) - hp(src)
    return float((dn * do).sum() / max((dn * dn).sum(), 1e-12))


# ---------------------------------------------------------------- 2.1.16 candidate: level-matched tone and colour

def box_down(x, k):
    """Mean over non-overlapping k x k boxes (in linear light for RGB input)."""
    h, w = x.shape[:2]
    H, W = h // k, w // k
    return x[:H * k, :W * k].reshape(H, k, W, k, -1).mean((1, 3))


def level_match(f, a, tile=16, bins=16, box=4, prior=2.0, strength=(1., 1., 1.), slice_box=0, blur_tiles=0,
                return_grid=False, flat=None, dsmooth=0, presmooth=0, stride=1):
    """Bilateral grid of the frame's minus the answer's OKLab, over (tile x tile) pixel cells and `bins` levels of the
    frame's OKLab L. Statistics come from box x box means in linear light, so NR's own fine detail (zero-mean
    locally) cancels; the tone curve and colour shift do not. The pixel takes the trilinear normalized interpolation
    at its own position and its own L (or the mean of a slice_box neighbourhood); `prior` pseudo-samples shrink
    sparse cells toward zero."""
    h, w = f.shape[:2]
    lf, la = s2l(f), s2l(a)
    if presmooth:
        sf = uniform_filter(lf, (presmooth, presmooth, 1), mode='nearest')
        sa = uniform_filter(la, (presmooth, presmooth, 1), mode='nearest')
    else:
        sf, sa = lf, la
    mf, ma = box_down(sf, box), box_down(sa, box)
    if stride > 1:
        mf, ma = mf[::stride, ::stride], ma[::stride, ::stride]
    Lf, La = lab(mf), lab(ma)
    d = Lf - La
    if dsmooth:
        d = uniform_filter(d, (dsmooth, dsmooth, 1), mode='nearest')
    wpx = np.ones(Lf.shape[:2])
    if flat is not None:
        # weight by source flatness: max |L - neighbour| in 3x3 of the frame's L
        Lfull = lab(lf)[..., 0]
        g = (maximum_filter(Lfull, 3, mode='nearest') - minimum_filter(Lfull, 3, mode='nearest'))
        if box > 1:
            g = box_down(g[..., None], box)[..., 0]
        if stride > 1:
            g = g[::stride, ::stride]
        wpx = 1 - smooth(flat[0], flat[1], g)
    H, W = Lf.shape[:2]
    # sample position (box centre) in pixels -> tile index
    cy = (np.arange(H) * box * stride + box / 2) // tile
    cx = (np.arange(W) * box * stride + box / 2) // tile
    th, tw = (h + tile - 1) // tile, (w + tile - 1) // tile
    tyi = np.repeat(cy[:, None], W, 1).astype(int)
    txi = np.repeat(cx[None, :], H, 0).astype(int)
    lv = np.clip(Lf[..., 0], 0, 1) * bins - .5
    b0 = np.floor(lv).astype(int)
    t = lv - b0
    grid = np.zeros((th, tw, bins, 4), np.float64)
    for db, wb in ((0, 1 - t), (1, t)):
        bb = np.clip(b0 + db, 0, bins - 1)
        np.add.at(grid, (tyi, txi, bb, 0), wb * wpx)
        for c in range(3):
            np.add.at(grid, (tyi, txi, bb, c + 1), wb * wpx * d[..., c])
    if blur_tiles:
        from scipy.ndimage import uniform_filter as uf
        grid = uf(grid, (2 * blur_tiles + 1, 2 * blur_tiles + 1, 1, 1), mode='nearest') * (2 * blur_tiles + 1) ** 2
    # slice
    lfull = lab(lf)
    Lp = lfull[..., 0]
    if slice_box:
        Lp = lab(uniform_filter(lf, (slice_box, slice_box, 1), mode='nearest'))[..., 0]
    yy, xx = np.mgrid[0:h, 0:w]
    fx, fy = (xx + .5) / tile - .5, (yy + .5) / tile - .5
    x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = fx - x0, fy - y0
    lvp = np.clip(Lp, 0, 1) * bins - .5
    pb0 = np.floor(lvp).astype(int)
    tb = lvp - pb0
    num = np.zeros((h, w, 3))
    den = np.zeros((h, w))
    for dy, wy in ((0, 1 - ty), (1, ty)):
        for dx, wx in ((0, 1 - tx), (1, tx)):
            by, bx = np.clip(y0 + dy, 0, th - 1), np.clip(x0 + dx, 0, tw - 1)
            for db, wb in ((0, 1 - tb), (1, tb)):
                bb = np.clip(pb0 + db, 0, bins - 1)
                g = grid[by, bx, bb]
                wt = wx * wy * wb
                num += wt[..., None] * g[..., 1:]
                den += wt * g[..., 0]
    corr = num / (den + prior)[..., None]
    out = lab(la) + corr * np.array(strength)
    rgb = l2s(np.maximum(unlab(out), 0))
    return (rgb.astype(np.float32), grid) if return_grid else rgb.astype(np.float32)


def detail_kept2(src, method, seed=0, **nrkw):
    """Share of NR's intended detail (the unsharp term) that survives a correction: run it on the answer with and
    without that term and project the difference."""
    nr1 = nr_model(src, seed=seed, **nrkw)
    nr0 = nr_model(src, seed=seed, **dict(nrkw, detail=0.0))
    o1, o0 = method(src, nr1), method(src, nr0)
    dn = lab(s2l(nr1))[..., 0] - lab(s2l(nr0))[..., 0]
    do = lab(s2l(o1))[..., 0] - lab(s2l(o0))[..., 0]
    return float((dn * do).sum() / max((dn * dn).sum(), 1e-12))
