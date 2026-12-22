"""Signed cross-errors against two disjoint reference seeds. All sums in FP64.
No truncation to zero before or after pooling. A nonpositive estimate has no dB.
"""

import math
import numpy as np
from .scenes import WARM, shift


def merge(rows):
    result = {}
    for d in rows:
        for k, v in d.items():
            result[k] = result.get(k, 0) + v
    return result


def dot(a, b):
    if a.shape != b.shape:
        raise ValueError("unaligned residual pairs")
    return float(np.sum(np.multiply(a, b, dtype=np.float64), dtype=np.float64))


def db(mse):
    return 10 * math.log10(255**2 / mse) if mse > 0 else None


def full(c, raw):
    # The raw one-call path only. Include paired-seed and historical same-seed
    # PSNR for orientation. No candidate is selected on full images.
    roi = slice(WARM, None)
    u = raw[roi].astype("f8") * 255
    e0 = u - c["p2"][roi].astype("f8") * 255
    e1 = u - c["r1"][roi].astype("f8") * 255
    e2 = u - c["r2"][roi].astype("f8") * 255
    gap = e1 - e2

    def db_sum(err):
        return sum(db(dot(z, z) / z.size) for z in err)

    return dict(
        same=dot(e0, e0),
        cross=dot(e1, e2),
        seed=dot(gap, gap),
        p=u.size // 3,
        same_db_sum=db_sum(e0),
        seed_db_sum=db_sum(gap),
        frames=len(u),
    )


def full_summary(d):
    return dict(
        frames=d["frames"],
        pixels=d["p"],
        same_seed_db=db(d["same"] / (3 * d["p"])),
        same_seed_mean_frame_db=d["same_db_sum"] / d["frames"],
        transport_cross=d["cross"] / (3 * d["p"]),
        transport_cross_db=db(d["cross"] / (3 * d["p"])),
        R1_R2_db=db(d["seed"] / (3 * d["p"])),
        R1_R2_mean_frame_db=d["seed_db_sum"] / d["frames"],
    )


def packed(a, b, mask):
    x, y = a[mask], b[mask]
    return dict(p=len(x), cross=dot(x, y))


def region(e1, e2, miss, mask):
    # Code-domain opponent differences (R-G,B-G), not a perceptual colour model.
    a, b = e1[mask], e2[mask]
    d = dict(
        p=len(a),
        cross=dot(a, b),
        chroma=dot(a[:, [0, 2]] - a[:, 1:2], b[:, [0, 2]] - b[:, 1:2]),
        grad=0.0,
        edges=0,
        bias=0.0,
    )
    if miss is not None:
        d["missing"] = dot(miss[0][mask], miss[1][mask])
    for i, channel in enumerate("rgb"):
        d[channel] = float((a[:, i].sum(dtype="f8") + b[:, i].sum(dtype="f8")) * 0.5)
    for j, key in enumerate(("A", "B")):
        q = packed(e1[j::2], e2[j::2], mask[j::2])
        d[key + "_cross"] = q["cross"]
        d[key + "_pixels"] = q["p"]
    for x, y, m in zip(e1, e2, mask):
        if not m.any():
            continue
        d["bias"] += dot(
            x[m].mean(axis=0, dtype="f8"), y[m].mean(axis=0, dtype="f8")
        ) * int(m.sum())
        for axis in (0, 1):
            ok = np.swapaxes(m, 0, axis)
            ok = ok[1:] & ok[:-1]

            def gradient(z):
                z = np.swapaxes(z, 0, axis)
                return (z[1:] - z[:-1])[ok]

            d["edges"] += int(ok.sum())
            d["grad"] += dot(gradient(x), gradient(y))
    return d


def readable(s):
    p = s["p"]
    if not p:
        return None
    val = s["cross"] / (3 * p)
    out = dict(pixels=p, cross=val, cross_db=db(val))
    if "grad" not in s:
        return out
    out.update(
        missing_cross=s.get("missing") / (3 * p) if "missing" in s else None,
        frame_bias_cross=s["bias"] / (3 * p),
        bias_rgb=[s[k] / p for k in "rgb"],
        chroma_cross=s["chroma"] / (2 * p),
        detail_cross=s["grad"] / (3 * s["edges"]) if s["edges"] else None,
        A_cross=s["A_cross"] / (3 * s["A_pixels"]) if s["A_pixels"] else None,
        B_cross=s["B_cross"] / (3 * s["B_pixels"]) if s["B_pixels"] else None,
    )
    return out


def parity(c, e1, e2):
    # Track a background sample across a three-frame run with no reset of
    # the exposure clock. A pure alternating error (-1)^t * a gives amplitude a.
    count = 0
    acc = 0.0
    m = c["age"]
    for t in range(WARM + 1, len(m) - 1):
        left = c["path"][t, 0] - c["path"][t - 1, 0]
        right = c["path"][t, 0] - c["path"][t + 1, 0]
        ok = (
            (m[t] >= 2)
            & (m[t] <= 5)
            & (shift(m[t - 1], *left) == m[t] - 1)
            & (shift(m[t + 1], *right) == m[t] + 1)
        )

        def high(e):
            return (
                2 * e[t][ok] - shift(e[t - 1], *left)[ok] - shift(e[t + 1], *right)[ok]
            ) * 0.25

        acc += dot(high(e1), high(e2))
        count += int(ok.sum())
    return dict(p=count, cross=acc)


def trail(c, errors, clean):
    ok = c["exposed"]
    # Matched images, motion, light and routing decision at selected pixels.
    d1, d2 = (e[ok] - u[ok] for e, u in zip(errors, clean))
    return dict(cross=dot(d1, d2), p=len(d1))
