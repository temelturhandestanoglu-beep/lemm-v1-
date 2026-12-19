"""Deterministic CPU stress tests for regional SDR matching. Run with python -I -B."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regional216 import apply  # noqa: E402
from regional_check216 import check  # noqa: E402


def oklab(code, bits):
    # Independent float64 evaluation of the published sRGB -> OKLab equations.
    s = code / ((1 << bits) - 1)
    r, g, b = np.moveaxis(np.where(s <= .04045, s/12.92, ((s+.055)/1.055)**2.4), -1, 0)
    l = np.cbrt(.4122214708*r + .5363325363*g + .0514459929*b)
    m = np.cbrt(.2119034982*r + .6806995451*g + .1073969566*b)
    t = np.cbrt(.0883024619*r + .2817188376*g + .6299787005*b)
    return np.stack((.2104542553*l + .7936177850*m - .0040720468*t,
                     1.9779984951*l - 2.4285922050*m + .4505937099*t,
                     .0259040371*l + .7827717662*m - .8086757660*t))


def perceptual(f, a, b, bits):
    target, nr, result = (oklab(image, bits) for image in (f, a, b))
    old, new = nr - target, result - target
    eps = 2e-12
    assert (np.abs(new[0]) <= np.abs(old[0]) + eps).all(), 'increased lightness error'
    # Neutral RGB has no chroma. The rounded published matrix introduces a tiny residual.
    neutral = (np.ptp(f, axis=-1) == 0) & (np.ptp(a, axis=-1) == 0) & (np.ptp(b, axis=-1) == 0)
    assert (neutral | (np.hypot(*new[1:]) <= np.hypot(*old[1:]) + eps)).all(), 'increased chroma error'
    h, w = f.shape[:2]
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        y, x = np.indices((h-dy, w-abs(dx)))
        x += int(dx < 0)
        u, v = (p[:, y+dy, x+dx] - p[:, y, x] for p in (nr, result))
        assert (np.sign(u[0]) * v[0] + eps >= np.abs(u[0])).all(), 'weaker lightness step'
        assert (np.hypot(*v[1:]) + eps >= np.hypot(*u[1:])).all(), 'weaker chroma step'
        assert (u[1]*v[1] + u[2]*v[2] >= -eps).all(), 'reversed chroma step'


def run(f, a, bits, strength=1., rejected=None):
    dtype = np.uint8 if bits == 8 else np.uint16
    # Validate before narrowing so a wrapped fixture cannot hide an invalid endpoint.
    assert min(f.min(), a.min()) >= 0 and max(f.max(), a.max()) < 1 << bits
    f, a = f.astype(dtype), a.astype(dtype)
    f.flags.writeable = a.flags.writeable = False
    out = apply(f, a, bits=bits, strength=strength, rejected=rejected)
    changed = check(f, a, out, bits)
    assert changed == np.count_nonzero(np.any(out != a, axis=-1))
    if strength == 0:
        assert changed == 0
    if changed:
        perceptual(f, a, out, bits)
    return out, changed


def split(bits):
    # The two corrections reinforce an existing strong edge in the game image.
    unit = 1 << (bits - 8)
    a = np.full((17, 35, 3), 40 * unit, np.int16)
    a[:, 16:] = 180 * unit
    f = a + np.where(a == 40 * unit, -8, 8) * unit
    run(f, a, bits, 0.)
    baseline, changed = run(f, a, bits)
    assert changed > 0, ('positive split was bypassed', bits)
    # A single correct pixel vetoes its entire flat region. A clean frame alone
    # would permit it again. Carrying the rejection mask must prevent that cycle.
    col = 5 if np.any(baseline[:, :16] != a[:, :16]) else 26
    region = np.s_[:, :16] if col < 16 else np.s_[:, 16:]
    conflict = f.copy()
    conflict[8, col] = a[8, col]
    rejected = np.zeros(27, dtype=bool)
    for t in range(96):
        before = rejected.copy()
        source = conflict if t % 7 == 2 else f
        out, _ = run(source, a, bits, rejected=rejected)
        assert np.all(~before | rejected), ('retired direction returned', bits, t)
        if t < 2:
            assert np.array_equal(out, baseline)
        else:
            assert np.array_equal(out[region], a[region]), ('veto flickered', bits, t)
    fresh, _ = run(f, a, bits, rejected=np.zeros_like(rejected))
    assert np.array_equal(fresh, baseline)
    print(f'PASS RGB{bits} positive split {changed}/{a.shape[0]*a.shape[1]} pixels, zero strength, 96-frame veto')


def fine_detail(bits):
    unit = 1 << (bits - 8)
    y, x = np.indices((67, 69))
    shapes = ((x == 32) & (y == 64), x == 16, y == 63, x == y, x + y == 66, (x + y) % 2 == 0)
    for mask in shapes:
        for signal in ((1, 1, 1), (0, 0, -1), (1, -1, 0)):
            # The feature is exactly one native code, including at 10 bits.
            a = 100 * unit + mask[..., None] * np.array(signal)
            for bias in (-8, 0, 8):
                f = np.full_like(a, (100 + bias) * unit)
                out, _ = run(f, a, bits)
                step = out.astype(np.int32) - a
                assert np.all(step == step[0, 0]), ('changed thin feature', bits, signal, bias)
    # Horizontal and vertical growth would be legal. Only the diagonal loses a code.
    f = np.repeat(np.array([[40, 180], [180, 40]], np.int32)[..., None], 3, axis=2) * unit
    a = f.copy()
    a[1, 1] += 1
    for view in (np.s_[:], np.s_[:, ::-1]):
        run(f[view], a[view], bits)
        try:
            check(f[view], a[view], f[view], bits)
        except AssertionError:
            continue
        raise AssertionError(('checker accepted erased diagonal detail', bits))
    # Moving toward the game in all seven linear projections can still increase
    # chromatic error (first patch) or lightness error (second patch) in OKLab.
    for src, nr in [([205, 35, 128], [196, 19, 120]), ([94, 13, 3], [87, 23, 18])]:
        run(np.array([[src]]) * unit, np.array([[nr]]) * unit, bits)
    print(f'PASS RGB{bits} one-code NR detail, chroma, two diagonal negative controls')


def random_pair(rng, bits, kind):
    unit, top = 1 << (bits - 8), (1 << bits) - 1
    sizes = (1, 2, 3, 5, 7, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65, 66)
    h, w = rng.choice(sizes, 2)
    shape = (h, w, 3)
    y, x = np.indices((h, w))
    if kind == 0:  # Arbitrary conflicting colours, including the endpoints.
        return tuple(rng.integers(0, top + 1, shape, dtype=np.int32) for _ in range(2))
    if kind == 1:  # Achromatic motion with one-code opponent perturbations.
        a = rng.integers(21*unit, 231*unit, (h, w, 1)) + rng.integers(-1, 2, shape)
        d = rng.integers(-16, 17, (1, 1, 1)) * unit + rng.integers(-1, 2, shape)
    elif kind == 2:  # Strong diagonal, varying sub-code bias at 10 bits.
        mask = x + rng.choice([-1, 1]) * y >= rng.integers(-h, w)
        a = np.repeat(np.where(mask, 190, 52)[..., None], 3, axis=2) * unit
        d = np.where(mask[..., None], 1, -1) * rng.integers(4*unit, 12*unit + 1, shape)
    elif kind == 3:  # Just below, on and above the minimum permitted edge.
        pattern = np.where(x < w//2, 0, 1)[..., None]
        a = 74*unit + pattern * (12*unit + rng.integers(-1, 2, (1, 1, 3)))
        d = (2*pattern - 1) * 6*unit
    elif kind == 4:  # Constant slope, a kink and alternating curvature.
        ramp = np.minimum(x, 9) * (12*unit) + 35*unit
        a = np.repeat(ramp[..., None], 3, axis=2) + rng.integers(-1, 2, shape)
        d = np.where((x + y) % 2, -7, 7)[..., None] * unit
    elif kind == 5:  # Saturated game colours, coherent drift directed toward endpoints.
        f = rng.choice([0, top], shape)
        return f, np.where(f == 0, 8*unit, top - 8*unit)
    elif kind == 6:  # Existing high-contrast detail with a coherent colour cast.
        a = rng.integers(21*unit, 231*unit, shape)
        d = rng.integers(-16*unit, 16*unit + 1, (1, 1, 3))
    elif kind == 7:  # Low chroma, equal or opposing edits at the proposal threshold.
        a = rng.integers(30*unit, 211*unit, (1, 1, 1)) + rng.integers(-2, 3, shape)
        d = rng.choice([-1, 1], (h, w, 1)) * (3*unit + rng.integers(-1, 2, shape))
    else:  # Binary shapes with new extrema and a coherent bias on each side.
        mask = (x < y) if kind == 8 else (rng.random((h, w)) > .5)
        low, high = rng.integers(20*unit, 85*unit), rng.integers(130*unit, 230*unit)
        a = np.repeat(np.where(mask, low, high)[..., None], 3, axis=2)
        d = np.where(mask[..., None], -1, 1) * rng.integers(4*unit, 11*unit, (h, w, 1))
    return a + d, a


def main():
    for bits in (8, 10):
        split(bits)
        fine_detail(bits)
        rng = np.random.default_rng(216000 + bits)
        active = 0
        cases = 1280
        for i in range(cases):
            f, a = random_pair(rng, bits, i % 10)
            strength = rng.choice([0., .125, .25, .499, .5, .75, 1., 1.])
            try:
                _, changed = run(f, a, bits, strength)
            except AssertionError as error:
                raise AssertionError(('random case', bits, i, strength, f.shape)) from error
            active += changed > 0
        print(f'PASS RGB{bits} {cases} deterministic cases, {active} with changes')


if __name__ == '__main__':
    main()
