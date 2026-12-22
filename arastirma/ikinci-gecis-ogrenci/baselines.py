# SPDX-License-Identifier: GPL-3.0-or-later
"""Numerical baselines for the Lemmylevni 470134b9 network proxy.

Both inputs must be matching H,W,3 encoded RGB in [0,1]: P is the input
actually seen by the network, N its first answer. Outputs are float32 in
that space before the final RGBA16F store, compose and presentation.
These are CPU ports, not measurements from the game or bit-exact emulation.

Sources at that commit:
* OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc (lines 192,198,204)
* third_party/mochizuki/windows/src/core/nr_renodx.cpp (2413-17,2714-45)
* third_party/mochizuki/windows/shaders/renodx-fast/st_{prep,box,apply}.comp
  and st_math.glsl.
"""

import numpy as np


def _inputs(src, p1):
    p, n = np.asarray(src, np.float32), np.asarray(p1, np.float32)
    if p.shape != n.shape or p.ndim != 3 or p.shape[2] != 3 or not p.size:
        raise ValueError("Expected two H,W,3 RGB arrays")
    if any(not np.isfinite(x).all() or x.min() < 0 or x.max() > 1 for x in (p, n)):
        raise ValueError("Expected finite normalized proxy RGB")
    return p, n


def _dec(c):
    return np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)


def _enc(lin):
    c = np.clip(lin, 0, 1)
    return np.where(c > 0.0031308, 1.055 * c ** (1 / 2.4) - 0.055, c * 12.92)


def _smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def edit(src, p1):
    """Mode 10, k=2, base=0. Not the no-motion Interleaved fallback."""
    p, n = map(_dec, _inputs(src, p1))
    floor = 1 / 1024
    peak = np.maximum(p.max(axis=-1, keepdims=True), floor)
    diff = np.log2(np.maximum(n, floor)) - np.log2(np.maximum(p, floor))
    trust = _smooth(floor, 1 / 64, peak) * _smooth(peak / 256, peak / 64, p)
    return _enc(n * np.exp2(trust * diff))


def _lab(c):
    r, g, b = np.moveaxis(_dec(c), -1, 0)
    l = np.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = np.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = np.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    )


def _lin(L, a, b):
    l = L + 0.3963377774 * a + 0.2158037573 * b
    m = L - 0.1055613458 * a - 0.0638541728 * b
    s = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l * l * l, m * m * m, s * s * s
    return np.stack(
        (
            4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
        ),
        axis=-1,
    )


def _inside(rgb):
    return ((rgb >= -1e-6) & (rgb <= 1 + 1e-6)).all(axis=-1)


def _soft(L, extra):
    x = np.clip(L, 1e-4, 1 - 1e-4)
    e = np.exp(-np.abs(extra) / np.where(extra < 0, x, 1 - x))
    return np.where(extra < 0, x * e, 1 - (1 - x) * e)


def _boost(L, a, b, amp, da, db, f, t):
    # st_apply.comp at7. The scale is kept below unity for lightening.
    y = _soft(L, (t - 1) * amp)
    g = np.minimum(1, np.sqrt(y / np.maximum(L, 1e-4)))
    k = (t - 1) / (1 + ((t - 1) / 1.5) ** 4) ** 0.25
    u, v = (a + k * f * da) * g, (b + k * f * db) * g
    # atan2 of cross and dot is unchanged by normalization of the vectors.
    rot = np.where(
        (np.hypot(a, b) > 0.005) & (np.hypot(u, v) > 1e-6),
        0.3 * np.arctan2(u * b - v * a, u * a + v * b),
        0,
    )
    cs, sn = np.cos(rot), np.sin(rot)
    return y, u * cs - v * sn, u * sn + v * cs


def extrapolate(src, p1):
    """Mode 9, strength 2 (k=1.77), halo limit OFF, Fine detail 0.

    With those defaults the guided term B cancels:
    B + 0*F + 1*(dL-B-F) = dL-F. Retain the ring floor and the 12-step
    gamut search. Fine and L assume nearest-half storage. Hardware rounding
    and GLSL transcendental functions can differ.
    """
    p, n = _inputs(src, p1)
    X, x, z = _lab(p)
    L, a, b = _lab(n)
    delta = L - X
    h, w = L.shape
    border = np.pad(delta, 2, mode="edge")
    s = np.zeros_like(L)
    weights = (1, 4, 6, 4, 1)
    for iy, wy in enumerate(weights):
        for ix, wx in enumerate(weights):
            s += (wx * wy) * border[iy : iy + h, ix : ix + w]
    fine = (delta - s / 256).astype(np.float16).astype(np.float32)
    amp = delta - fine
    da, db = a - x, b - z
    rel = np.hypot(da, db) / (np.hypot(x, z) + 0.01) / 0.3
    floor = 0.6 * _smooth(0.4, 0.65, L)
    f = floor + (1 - floor) / (1 + rel * rel)
    vals = (L, a, b, amp, da, db, f)
    t = np.full_like(L, 1.77)
    y, u, v = _boost(*vals, t)
    rgb = _lin(y, u, v)
    bad = ~_inside(rgb)
    if bad.any():
        args = tuple(q[bad] for q in vals)
        hi = t[bad]
        lo = np.ones_like(hi)
        for _ in range(12):
            mid = (lo + hi) * 0.5
            ok = _inside(_lin(*_boost(*args, mid)))
            lo, hi = np.where(ok, mid, lo), np.where(ok, hi, mid)
        t[bad] = lo
        y[bad], u[bad], v[bad] = _boost(*args, lo)
        rgb[bad] = _lin(y[bad], u[bad], v[bad])
    # pc.ring=2, pc.fine=0. Use the darker bound only.
    padded = np.pad(L.astype(np.float16).astype(np.float32), 1, mode="edge")
    local_min = np.lib.stride_tricks.sliding_window_view(padded, (3, 3)).min(
        axis=(-1, -2)
    )
    bound = np.minimum(_soft(L, (t - 1) * (amp + fine)), local_min)
    alt = _lin(np.maximum(y, bound), u, v)
    result = np.where(_inside(alt)[..., None], alt, rgb)
    return np.where(_inside(result)[..., None], _enc(result), n).astype(np.float32)
