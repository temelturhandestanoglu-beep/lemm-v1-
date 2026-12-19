"""Strict production property checks, including the rejected approaches' actual negative controls."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu_ref as ref  # noqa: E402
import quality216 as q  # noqa: E402
import warp216  # noqa: E402


def certified(f, a, power=1.):
    # An independent interval oracle. Translation is maximal before strength scaling.
    out = ref.integer_match(f, a, power)
    d = out - a
    assert np.all(d == d[0, 0])
    assert np.all(out >= np.minimum(f, a)) and np.all(out <= np.maximum(f, a))
    if power == 1.:
        for k in range(3):
            left = f[..., k].astype(np.int32) - out[..., k]
            assert left.min() <= 0 <= left.max()
    return out


def normalized(f, a, strength=1.):
    return certified(np.rint(f*255).astype(np.int16), np.rint(a*255).astype(np.int16), strength).astype(np.float32)/255


def main():
    warp216.group_addresses()
    assert q.fine_detail(normalized) == (0, 0, 0)
    # Check both real texture in the input and texture only in NR.
    assert q.dark_texture(normalized) == (0, 0)
    assert q.alternating(normalized) == 0
    assert q.recover(normalized) == 0
    f = np.full((192, 192, 3), (120, 120, 120), np.uint8)
    a = f.copy()
    a[:, :96, 0] += 20
    assert np.array_equal(certified(f, a), a)
    f[:] = 161
    a[:] = 151
    a[80:112, 80:112] = f[80:112, 80:112] = (194, 150, 130)
    assert np.array_equal(certified(f, a), a)
    print('PASS adjacent materials and 32x32 skin patch: reference veto, no colour spill')
    # Test every possible residual, both signs, low bits, half-integer ties and extreme values.
    for levels in (255, 1023):
        x = np.arange(levels+1, dtype=np.float32)
        n = (x/levels).astype(np.float16)
        for half in (n, np.where(n > x/levels, np.nextafter(n, np.float16(-np.inf)), n)):
            np.testing.assert_array_equal(np.rint(half.astype(np.float32)*levels), x)
        for amount in range(-levels, levels+1):
            base = np.full((2, 2, 3), max(-amount, 0), np.int32)
            frame = base + amount
            for strength in (.5, 1.):
                np.testing.assert_array_equal(certified(frame, base, strength), base+round(amount*strength))
        print('PASS all signed shifts and FP16 truncation/rounding', levels+1)
    rng = np.random.default_rng(19122026)
    count = 0
    for h, w in ((1, 1), (3, 5), (31, 32), (32, 31), (33, 33), (65, 63), (169, 267), (367, 643),
                 (709, 1235), (1081, 1919), (1440, 2560), (2160, 3840)):
        base = rng.integers(0, 256, (h, w, 3), dtype=np.uint8)
        assert np.array_equal(certified(base, base), base)
        count += w*h
    print('PASS identity', count, 'RGB8 pixels')
    for h, w in ((1440, 2560), (2160, 3840)):
        f, a = warp216.sequence(h, w, 93, 1)[0]
        out = certified(f, a)
        old = np.abs(f.astype(np.int32)-a).mean()
        new = np.abs(f.astype(np.int32)-out).mean()
        print(f'{w}x{h} mixed RGB8 shifts {out[0,0]-a[0,0]}, mean error {old:.5f} -> {new:.5f}')
        # The same complex image with per-pixel variation on top of coherent bias.
        f = np.clip(f, 20, 230)
        a = f.astype(np.int16) + np.array([-6, +5, -4], np.int16)
        a[::3, ::3] += np.array([-7, +1, -4], np.int16)
        for strength in (.25, .5, .75, 1.):
            out = certified(f, a, strength)
            assert np.all(out - a == np.rint(np.array([6, -5, 4])*strength))
        print(f'{w}x{h} coherent shifts, mean error {np.abs(f-a).mean():.5f} -> {np.abs(f-out).mean():.5f}')
    print('PASS strict direction, identity, no erased or invented gradients')


if __name__ == '__main__':
    main()
