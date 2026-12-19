"""Evaluate the regional CPU prototype separately from the production shader.

python -I -B regional_eval216.py [--full] [--capture directory]
--capture accepts a single same-frame RGB8 SDR triplet from FrameCompare216.h.
There is no game hook, writeback, blending with previous colours or synthetic FPS estimate.
"""
import argparse
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mixed_scenes216 as scenes  # noqa: E402
import regional216 as reg  # noqa: E402
from regional_check216 import check  # noqa: E402
from regional_stress216 import perceptual  # noqa: E402


def error(f, a):
    return np.abs(f.astype(np.int16) - a.astype(np.int16)).mean()


def audit(f, a, b, bits):
    changed = check(f, a, b, bits)
    if changed:
        # The independently coded oracle checks the overlap row twice, never skips a seam.
        for row in range(0, len(a), 64):
            sl = slice(row, row+65)
            if not np.array_equal(a[sl], b[sl]):
                perceptual(f[sl], a[sl], b[sl], bits)
        assert error(f, b) < error(f, a)
    return changed


def pair(name, *args):
    if name == 'relief':
        return scenes.relief(*args)
    return (scenes.pair if name in scenes.NAMES else scenes.extra_pair)(name, *args)


def evaluate(names, w, h, phases):
    count = edited = pixels = active = 0
    for bits in (8, 10):
        for name in names:
            rejected = np.zeros(27, bool)
            before = after = total = hits = 0
            for t in range(phases):
                f, a = pair(name, w, h, bits, t)
                b = reg.apply(f, a, bits, rejected=rejected)
                n = audit(f, a, b, bits)
                count += 1
                active += int(n > 0)
                hits += int(n > 0)
                pixels += w*h
                edited += n
                total += n
                before += error(f, a)
                after += error(f, b)
                if name == 'relief':
                    # Unchanged surround and correctly preserved one-code engravings.
                    blue = a[..., 2] < 90 * (1 << (bits-8))
                    assert np.all(b[blue] == a[blue] - (1 << (bits-8)))
                    assert np.array_equal(b[~blue], a[~blue])
                    assert n > w*h//4
                if name in ('identity', 'conflict'):
                    assert n == 0
            print(f'RGB{bits} {w}x{h} {name:10} active {hits}/{phases} pixels {total} '
                  f'MAE {before/phases:.6f} -> {after/phases:.6f}', flush=True)
    print('PASS scenes', count, 'active', active, 'pixels', pixels, 'edits', edited, flush=True)


def red_controls():
    for bits in (8, 10):
        # Already passed RGB, opponent, luma and per-pixel OKLab gates, but fine contrast shrank.
        f, a = scenes.extra_pair('torch', bits=bits)
        key, amount = reg.propose(f, a, bits, 1.)
        b = reg.translated(a, key, amount, reg.certify(f, a, key, amount, bits))
        assert check(f, a, b, bits) > 0
        _, l, c = reg.contrast_losses(a, b, bits)
        assert l and c
        old, new = (reg.lab(x, bits)[..., 0] for x in (a, b))
        hair = lost = 0
        largest = 0.
        for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
            y, x = a.shape[:2]
            i = slice(0, y-dy), slice(max(0, -dx), x-max(0, dx))
            j = slice(dy, y), slice(max(dx, 0), x+min(0, dx))
            only_nr = np.all(f[i] == f[j], -1) & np.all(np.abs(a[i].astype(int)-a[j]) == 1, -1)
            d0, d1 = (np.abs(x[i]-x[j])[only_nr] for x in (old, new))
            hair += len(d0)
            lost += np.count_nonzero(d0-d1 > 1e-12)
            largest = max(largest, np.max(1-d1/d0, initial=0.))
        assert hair and lost == hair
        safe = reg.apply(f, a, bits)
        assert audit(f, a, safe, bits) == 0
        print(f'RGB{bits} rejected torch: L {l}, ab {c}, hair loss {lost}/{hair}, max {largest:.6%}. '
              'Protected output identical to NR.')
        # One correct reference pixel must stop a global change. Measure collateral
        # changes at every OTHER pixel, including a remote half of the screen.
        unit = 1 << (bits-8)
        a = np.full((256, 256, 3), 40*unit, f.dtype)
        a[:, 128:] = 180*unit
        f = (a.astype(int) + np.where(a < 100*unit, -8*unit, 8*unit)).astype(a.dtype)
        state = np.zeros(27, bool)
        base = reg.apply(f, a, bits, rejected=state)
        different = f.copy()
        different[0, 0] = a[0, 0]
        changed = reg.apply(different, a, bits, rejected=state)
        restored = reg.apply(f, a, bits, rejected=state)
        assert np.array_equal(changed, restored)
        remote = int(np.count_nonzero(np.any(base[1:] != changed[1:], axis=-1))
                     + np.count_nonzero(np.any(base[0, 1:] != changed[0, 1:], axis=-1)))
        peak = int(np.abs(base.astype(int)-changed).max())
        assert remote == 32767 and peak == unit
        def replay():
            for frame in (f, different, f):
                yield frame, a

        locked = reg.preflight(replay, bits)
        for frame, nr in replay():
            copy = locked.copy()
            result = reg.apply(frame, nr, bits, rejected=copy)
            assert np.array_equal(locked, copy)
            assert np.array_equal(result, changed)
            assert audit(frame, nr, result, bits) == a.shape[0]*128
        print(f'RGB{bits} realtime BLOCKED: single veto moves {remote} other pixels by up to {peak} codes. '
              'No repeat when the source returns. Offline sequence pass: 0 remote changes.')


def bitmap(path):
    # Exact 24-bit top-down layout of FrameCompare216. Do not reinterpret other BMP encodings.
    with path.open('rb') as stream:
        head = stream.read(54)
        if len(head) != 54 or head[:2] != b'BM':
            raise ValueError(path)
        offset, dib, width, neg_h, planes, depth, compression = struct.unpack_from('<IIiiHHI', head, 10)
        if (offset, dib, planes, depth, compression) != (54, 40, 1, 24, 0):
            raise ValueError(path)
        if not (1 <= width <= 8192 and 1 <= -neg_h <= 8192):
            raise ValueError(path)
        pitch = (width*3 + 3) & ~3
        if path.stat().st_size != 54 + pitch*(-neg_h):
            raise ValueError(path)
        rows = np.fromfile(stream, np.uint8, count=pitch*(-neg_h)).reshape(-neg_h, pitch)
        return rows[:, :3*width].reshape(-neg_h, width, 3)[..., ::-1].copy()


def capture(folder):
    f, a, shown = (bitmap(folder/name) for name in ('oyun.bmp', 'nr.bmp', 'sonuc.bmp'))
    if f.shape != a.shape or a.shape != shown.shape:
        raise ValueError('different resolutions')
    result = reg.apply(f, a)
    print('regional edits', audit(f, a, result, 8))
    for name, data in (('raw NR', a), ('displayed', shown), ('offline regional', result)):
        print(name, 'mean absolute RGB8 error vs game', error(f, data))


if __name__ == '__main__':
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument('--full', action='store_true')
    options.add_argument('--capture', type=Path)
    args = options.parse_args()
    if args.capture:
        capture(args.capture)
    else:
        red_controls()
        names = scenes.NAMES + scenes.EXTRA + ('relief',)
        if args.full:
            evaluate(names, 161, 93, 64)
            evaluate(names, 643, 367, 4)
            evaluate(names, 3840, 2160, 1)
        else:
            evaluate(names, 161, 93, 2)
