"""Independent, paired SDR measurements. Never imported by the replay engine."""

import hashlib
from pathlib import Path

import numpy as np
from PIL import Image


def _luma(x):
    return 0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2]


def _mean(v):
    return float(np.mean(v, dtype=np.float64)) if v.size else None


def _area(row, key, mask):
    row[key + "_n"] = int(mask.sum())
    row[key + "_coverage"] = float(mask.mean())


def _box(a, k):
    lo = (k - 1) // 2
    b = np.pad(a, ((0, 0), (lo, k - 1 - lo), (lo, k - 1 - lo)), mode="edge")
    b = sum(b[:, i : i + a.shape[1]] for i in range(k))
    return sum(b[:, :, i : i + a.shape[2]] for i in range(k)) / (k * k)


def _detail(lum):
    low = _box(lum, 3)
    std = np.sqrt(np.maximum(_box(lum * lum, 3) - low * low, 0.0))
    dx = np.diff(lum, axis=2, append=lum[:, :, -1:])
    dy = np.diff(lum, axis=1, append=lum[:, -1:])
    return dict(
        luma=lum, scale2=_box(lum, 2), scale4=_box(lum, 4), contrast=std, texture=lum - low, dx=dx, dy=dy
    )


def _errors(y, ref, details, target):
    errors = {k: np.abs(details[k] - target[k]) for k in details}
    errors["gradient"] = 0.5 * (errors.pop("dx") + errors.pop("dy"))
    errors["mae"] = np.abs(y - ref).mean(-1)
    errors["chroma"] = np.abs(y - details["luma"][..., None] - (ref - target["luma"][..., None])).mean(
        -1
    )
    return errors


def _appearance(row, name, x, y, ref, groups, details, base):
    if ref is None:
        for key in groups:
            row[name + "_" + key + "_mae"] = None
        return
    target = _detail(_luma(ref))
    output = _errors(y, ref, details, target)
    raw = _errors(x, ref, base, target)
    a, b = y - x, ref - x
    strong = (b * b).sum(-1) >= 0.01**2
    for key, mask in groups.items():
        p = name + "_" + key
        active = mask & strong
        weak = mask & ~strong
        shadow = mask & (target["luma"] < 0.2)
        for suffix, area in [("", mask), ("_effect", active), ("_protect", weak), ("_shadow", shadow)]:
            _area(row, p + suffix, area)
        for who, errors in [("_", output), ("_x_", raw)]:
            for metric, error in errors.items():
                row[p + who + metric] = _mean(error[mask])
            row[p + who + "shadow"] = _mean(errors["luma"][shadow])
        row[p + "_protect"] = _mean(np.abs(a[weak]))
        aa, bb = a[active].astype("d"), b[active].astype("d")
        u, v, w = [float(arr.sum()) for arr in (aa * aa, bb * bb, aa * bb)]
        row[p + "_target_norm2"] = v
        row[p + "_gain"] = w / v if v else None
        row[p + "_energy"] = u / v if v else None
        row[p + "_cos"] = w / (u * v) ** 0.5 if u * v else None
        row[p + "_orthogonal"] = float(np.sqrt(np.mean((aa - w / v * bb) ** 2))) if v else None


def _trails(row, d, y, by, mask, cut):
    age = d["age"]
    base = mask & (age > 0) & ~cut[:, None, None]
    base[0] = False
    delta = d["old"] - d["bt"]
    norm = np.sqrt(np.sum(delta**2, -1))
    matched = np.max(np.abs(d["t"] - d["bt"]), -1) <= 1e-5
    _area(row, "unmatched", base & ~matched)
    _area(row, "ambiguous", base & matched & (norm < 0.02))
    visible = base & matched & (norm >= 0.02)
    proj = ((y - by) * delta).sum(-1) / np.maximum(norm, 0.02)
    for tag, m in [("1", age == 1), ("2", age == 2), ("3_6", (age >= 3) & (age <= 6)), ("7p", age >= 7)]:
        good = visible & m
        row["background" + tag] = _mean(np.abs((y - d["t"])[good]))
        for label, sign in [("ghost", 1), ("reverse", -1)]:
            k = label + tag
            _area(row, k, good)
            val = np.maximum(sign * proj[good], 0.0)
            row[k] = _mean(val)
            row[k + "_p95"] = float(np.percentile(val, 95)) if val.size else None
            row[k + "_area"] = _mean(val > 0.001)
    ages = age[visible].astype(int)
    row["decay"] = row["decay_censored"] = None
    if ages.size:
        n = np.bincount(ages)
        flagged = np.bincount(ages, weights=np.abs(proj[visible])) > 0.001 * n
        row["decay"] = int(np.flatnonzero(flagged).max(initial=0))
        row["decay_censored"] = int(flagged[-1])


def _temporal(row, d, lum, ref, mask, static, good, cut):
    f, h, w = lum.shape
    j, i = np.indices((h, w), dtype=np.float32)
    u = i + d["mv"][1:, ..., 0]
    v = j + d["mv"][1:, ..., 1]
    ok = good[1:] & (u >= 0) & (u <= w - 1) & (v >= 0) & (v <= h - 1)
    x, y = u.clip(0, w - 1).astype(int), v.clip(0, h - 1).astype(int)
    r, b = np.minimum(x + 1, w - 1), np.minimum(y + 1, h - 1)
    a, c = u - x, v - y
    t = np.arange(f - 1)[:, None, None]

    def aligned(z):
        top = z[t, y, x] * (1 - a) + z[t, y, r] * a
        bottom = z[t, b, x] * (1 - a) + z[t, b, r] * a
        return z[1:] - (top * (1 - c) + bottom * c)

    change = aligned(lum)
    diff = np.abs(change - aligned(ref))
    jump = ok.copy()
    jump[np.arange(f - 1) != 1] = False
    dark = d.get("dark", ref < 0.05).astype(bool)
    for key, values, group in [
        ("flicker", diff, ok),
        ("jump23", diff, jump),
        ("dark_flicker", diff, ok & dark[1:]),
        ("static_change", np.abs(change), ok & static[1:]),
    ]:
        _area(row, key, np.concatenate([np.zeros_like(mask[:1]), group]))
        row[key] = _mean(values[group])

    event = np.asarray(d.get("flash", d.get("event", np.zeros(f))), bool)
    recovery = []
    censored = 0
    error = np.abs(lum - ref)
    for k in np.flatnonzero(event & ~cut):
        prev = _mean(error[k - 1][mask[k - 1]])
        if k == 0 or prev is None:
            continue
        for q in range(k + 1, f):
            if cut[q] or event[q]:
                break
            e = _mean(error[q][mask[q]])
            if e is not None and e <= prev + 0.001:
                recovery.append(q - k)
                break
        else:
            censored += 1
            continue
        if cut[q] or event[q]:
            censored += 1
    row.update(
        recovery=_mean(np.asarray(recovery)), recovery_n=len(recovery), recovery_censored=censored
    )


def _check(image, shape):
    if image.shape != shape or not np.isfinite(image).all() or image.min() < 0 or image.max() > 1:
        raise ValueError("Expected shape-matched finite full-range linear SDR RGB")


def score(d, y, by, r=None):
    x, t = d["x"], d["t"]
    if x.ndim != 4 or x.shape[-1] != 3 or not x.size:
        raise ValueError("Expected F,H,W,3")
    for image in [x, y, by, t, d["bt"], r]:
        if image is not None:
            _check(image, x.shape)
    mask = ~d["hud"].astype(bool)
    cut = d["cut"].astype(bool)
    good = d["valid"].astype(bool) & mask & ~cut[:, None, None]
    good[0] = False
    moving = np.sum(d["mv"] ** 2, -1) > 0.05**2
    groups = dict(static=good & ~moving, moving=good & moving)
    row = dict(frames=len(x), pixels=mask.size)
    _area(row, "mae", mask)
    _area(row, "hud", ~mask)
    lum, ref = _luma(y), _luma(t)
    details, target, base = map(_detail, (lum, ref, _luma(x)))
    errors = _errors(y, t, details, target)
    for key, values in errors.items():
        row[key] = _mean(values[mask])
    skin, black = mask & d["skin"].astype(bool), mask & (ref < 0.05)
    _area(row, "skin", skin)
    _area(row, "black", black)
    row.update(
        hud_mae=_mean(np.abs((y - x)[~mask])),
        clip=_mean((((y <= 0) | (y >= 1)) & (t > 0) & (t < 1))[mask]),
        saturation=_mean(np.abs(np.ptp(y, -1) - np.ptp(t, -1))[mask]),
        black=_mean(np.abs(lum - ref)[black]),
        black_shift=_mean((lum - ref)[black]),
        skin=_mean(errors["chroma"][skin]),
    )
    a, b = _mean(lum[mask]), _mean(ref[mask])
    row["exposure_ev"] = float(np.log2(a / b)) if a and b else None
    _appearance(row, "t", x, y, t, groups, details, base)
    _appearance(row, "r", x, y, r, groups, details, base)
    _trails(row, d, y, by, mask, cut)
    _temporal(row, d, lum, ref, mask, groups["static"], good, cut)
    return row


def edge():
    f, h, w = 8, 24, 48
    shape = (f, h, w)
    rgb = np.full(shape + (3,), 0.1, np.float32)
    rgb[..., w // 2 :, :] = 0.8
    rgb[4:] = rgb[4:, :, ::-1, :].copy()
    d = {k: rgb.copy() for k in ("x", "t", "bx", "bt", "old")}
    d.update({k: np.zeros(shape, np.float32) for k in ("hud", "obj", "skin", "age")})
    d.update({k: np.ones(shape, np.float32) for k in ("valid", "depth", "bdepth")})
    d.update({k: np.zeros(shape + (2,), np.float32) for k in ("mv", "bmv")})
    d["cut"] = np.zeros(f, np.float32)
    d["cut"][::4] = 1
    d["valid"][::4] = 0
    return d


def _crossing(profiles, level):
    hit = (profiles[:, :-1] <= level) & (profiles[:, 1:] > level)
    i = np.argmax(hit, axis=1)
    k = np.arange(len(i))
    left = profiles[k, i]
    pos = i + (level - left) / np.maximum(profiles[k, i + 1] - left, 1e-8)
    return np.where(hit.any(1), pos, np.nan)


def edge_score(d, y):
    _check(y, d["t"].shape)
    w = y.shape[2]
    c = w // 2
    t = _luma(d["t"]).reshape(-1, w)
    flip = t[:, :1] > t[:, -1:]
    z = _luma(y).reshape(-1, w)
    z = np.where(flip, z[:, ::-1], z)
    t = np.where(flip, t[:, ::-1], t)
    lo = z[:, : c - 8].mean(1, keepdims=True, dtype=np.float64)
    hi = z[:, c + 8 :].mean(1, keepdims=True, dtype=np.float64)
    residual = z - t
    residual[:, :c] -= residual[:, : c - 8].mean(1, keepdims=True, dtype=np.float64)
    residual[:, c:] -= residual[:, c + 8 :].mean(1, keepdims=True, dtype=np.float64)
    band = residual[:, c - 8 : c + 8]
    out = dict(rows=len(z), pixels=band.size, plateau_error=float(np.abs(z - t).mean()))
    for j, a in enumerate(band.T):
        out[f"profile{j - 8:+}"] = _mean(a)
    for key, sign in [("bright", 1), ("dark", -1)]:
        mag = np.maximum(band * sign, 0)
        out[key + "_peak"] = float(mag.max())
        out[key + "_width"] = _mean((mag > 0.001).sum(1))
        out[key + "_energy"] = float((mag * mag).sum())
        out[key + "_fraction"] = _mean((mag > 0.001).any(1))
        for side, v in zip(["left", "right"], np.split(mag, 2, axis=1)):
            out[key + "_" + side + "_peak"] = float(v.max())

    norm = (z - lo) / np.maximum(hi - lo, 1e-8)
    p, q, s = [_crossing(norm, v) for v in (0.1, 0.5, 0.9)]
    good = np.isfinite(p + q + s) & (hi[:, 0] - lo[:, 0] > 0.02)
    out.update(
        width10_90=_mean((s - p)[good]),
        width_error=_mean(np.abs((s - p) - 0.8)[good]),
        position=_mean(q[good]),
        position_error=_mean(np.abs(q - c + 0.5)[good]),
        crossing_n=int(good.sum()),
        crossing_coverage=_mean(good),
    )
    return out


def controls():
    d = edge()
    t = d["t"]
    d["old"] = t.copy()
    d["old"][..., 0] = 1
    d["age"][1], d["age"][2] = 1, 2
    d["x"] = t.copy() - 0.05
    clean = score(d, t, d["bt"])
    edge_clean = edge_score(d, t)
    negatives = [
        clean[k]
        for k in (
            "ghost1",
            "ghost2",
            "reverse1",
            "reverse2",
            "flicker",
            "chroma",
            "mae",
            "texture",
            "gradient",
        )
    ]
    negatives.extend([edge_clean["bright_peak"], edge_clean["dark_peak"]])
    test = t.copy()
    test[1, ..., 0] += 0.04
    test[2, ..., 0] -= 0.03
    trail = score(d, test, d["bt"])
    ring = t.copy()
    ring[:4, :, 24] += 0.05
    ring[:4, :, 23] -= 0.06
    halo = edge_score(d, ring)
    flick = t.copy()
    flick[1::2] += 0.02
    shift = t.copy()
    shift[..., 1] += 0.04
    gain = score(d, (t + d["x"]) * 0.5, d["bt"], r=t)
    blur = np.repeat(_box(t[..., 0], 5)[..., None], 3, axis=-1)
    return dict(
        frames=len(t),
        clean_tests=len(negatives),
        clean_max=max(negatives),
        false_alarms=sum(z > 1e-6 for z in negatives),
        positive=trail["ghost1"],
        negative=trail["reverse2"],
        bright=halo["bright_peak"],
        dark=halo["dark_peak"],
        flicker=score(d, flick, d["bt"])["flicker"],
        chroma=score(d, shift, d["bt"])["chroma"],
        gain=gain["r_static_gain"],
        energy=gain["r_static_energy"],
        blur=edge_score(d, blur)["width_error"],
    )


def _srgb(a):
    v = np.clip(a, 0, 1)
    z = np.where(v < 0.0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - 0.055)
    return Image.fromarray(np.rint(z * 255).astype("uint8"))


def visuals(out: Path, d, y):
    out.mkdir(parents=True, exist_ok=True)
    x, t = d["x"], d["t"]
    _check(y, t.shape)
    k, h, w = len(x) // 2, x.shape[1], x.shape[2]
    full = _srgb(np.concatenate([x[k], y[k], t[k]], axis=1))
    full.save(out / "XYT.png")
    j, i = max(h // 2 - 12, 0), max(w // 2 - 12, 0)
    _srgb(np.concatenate([a[k, j : j + 24, i : i + 24] for a in (x, y, t)], axis=1)).save(
        out / "crop.png"
    )
    _srgb(0.5 + 4 * (y[k] - x[k])).save(out / "difference.png")
    _srgb(8 * np.abs(y[k] - t[k])).save(out / "error.png")
    seq = [_srgb(np.concatenate([a, b, c], axis=1)) for a, b, c in zip(x, y, t)]
    seq[0].save(out / "slow.png", save_all=True, append_images=seq[1:], duration=250, loop=0)
    reverse = hashlib.sha256(x[k].tobytes()).digest()[0] % 2
    for key, a in zip("AB", (y, x) if reverse else (x, y)):
        _srgb(a[k]).save(out / (key + ".png"))
    (out / "key.txt").write_text(f"frame={k}\nA,B={'Y,X' if reverse else 'X,Y'}\n", encoding="utf8")
