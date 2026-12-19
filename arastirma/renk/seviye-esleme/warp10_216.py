"""Flag 2048 with native R10G10B10A2 inputs on D3D12 WARP. Compare every projected code to gpu_ref.integer_match.

Run on Windows in the x64 MSVC environment. --cpu exercises only the packets and reference projections.
The reference and WARP tests use SDR code values. Neither measures a display, game or hardware GPU.
"""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu_ref  # noqa: E402
import warp216  # noqa: E402


def harness():
    # Adapt only the test's texture formats and bits10 argument. Keep the production shader and flags intact.
    src = (warp216.ROOT / 'tests/goruntu_koruma_warp.cpp').read_text(encoding='utf-8-sig')
    for old, new, count in (
        ('../OptiScaler/dlssnr/amd/GoruntuKoruma.h', (warp216.AMD / 'GoruntuKoruma.h').as_posix(), 1),
        ('g.Texture(w, h, DXGI_FORMAT_R8G8B8A8_UNORM)', 'g.Texture(w, h, DXGI_FORMAT_R10G10B10A2_UNORM)', 2),
        ('i == 3), false);', 'i == 3), true);', 1),
        ('blank, false, false)', 'blank, false, true)', 1),
        ('off, false, false)', 'off, false, true)', 1),
    ):
        assert src.count(old) == count, old
        src = src.replace(old, new)
    return src


def compile_harness(tmp, src):
    (tmp / 'rgb10.cpp').write_text(src, encoding='utf-8')
    subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX',
                    '/I' + str(warp216.AMD), 'rgb10.cpp', '/Fe:rgb10.exe', '/link', 'windowscodecs.lib'],
                   cwd=tmp, check=True, timeout=180)
    return tmp / 'rgb10.exe'


def packet(rgb, alpha):
    packed = alpha.astype('<u4') << 30
    for k in range(3):
        packed |= rgb[..., k].astype('<u4') << (10 * k)
    assert packed.nbytes == alpha.size * 4 and packed.dtype == '<u4'
    for k in range(3):
        np.testing.assert_array_equal((packed >> (10 * k)) & 1023, rgb[..., k])
    np.testing.assert_array_equal(packed >> 30, alpha)
    return packed


def alpha_plane(h, w, i):
    return (np.arange(h, dtype=np.uint16)[:, None] + np.arange(w, dtype=np.uint16) + i) & 3


def cases():
    # Every code in each channel, including neighbours with identical high eight bits.
    x = np.arange(1024, dtype=np.uint16)
    for label, ramp in (('gray', np.stack((x, x, x), -1)), ('colour', np.stack((x, x ^ 127, x ^ 255), -1))):
        image = np.broadcast_to(ramp, (35, 1024, 3))
        assert all(np.unique(image[..., c]).size == 1024 for c in range(3))
        yield label, [(image, image)], 1.

    # Both sides collapse to the exact same RGB8 value. A real match must still recover the low bits.
    # The cut on frame 3 and reversal must not leave a residual from earlier frames.
    frame = np.full((35, 67, 3), [402, 401, 402], dtype=np.uint16)
    pairs = [(frame, np.full_like(frame, [400, 403, 400] if i < 3 else [403, 400, 403])) for i in range(4)]
    for f, a in pairs:
        assert np.all(f != a)
        np.testing.assert_array_equal(np.rint(f * (255. / 1023)), np.rint(a * (255. / 1023)))
    yield 'low-bits', pairs, 1.

    # Keep a stationary target. The signed NR error reverses every frame, with and without the cut.
    y, x = np.indices((65, 97), dtype=np.int32)
    detail = np.stack((321 + x - y, 700 - x + y, 472 + (x ^ y) % 3), -1)
    pairs = [(detail, detail + np.array([3, -5, 1]) * (-1)**i) for i in range(12)]
    yield 'oscillation', pairs, 1.
    yield 'endpoints', [(np.full((9, 7, 3), [0, 1023, 0]), np.full((9, 7, 3), [1023, 0, 1023]))], 1.

    # All residuals share a direction per channel but have varying magnitudes. The final partial tile
    # supplies the tightest bound. A half strength must round signed ties once per channel, never per pixel.
    err = np.stack((4 + x % 11, -6 - y % 17, 8 + (x + y) % 19), -1)
    err[-1, -1] = [3, -5, 7]
    for strength in (1., .5, .75):
        yield 'uneven', [(detail + err, detail), (detail - err, detail)], strength

    # 289 tiles require a second pass through the single-group reduction loop. One matching pixel
    # vetoes one channel. A lone opposite sign vetoes the second, while the third remains eligible.
    y, x = np.indices((517, 519), dtype=np.int32)
    base = np.stack((300 + x, 700 - y, 500 + (x - y) % 2), -1)
    err = np.full_like(base, [14, -13, 11])
    err[-1, -1] = [0, 1, 1]
    yield 'mixed', [(base + np.roll(err, i, axis=-1), base) for i in range(3)], 1.
    err[-1, -1] = [-1, 1, -1]
    yield 'frozen', [(base + err, base), (base - err, base)], 1.

    # Odd sizes cross 2x2, 8x8, 16x16 and 32x32 boundaries. Derive the NR response before quantizing to ten bits.
    for h, w in ((9, 7), (33, 31), (367, 643)):
        big = warp216.canvas(h + 12, w + 24, seed=w + h)
        pairs = []
        for i in range(4):
            f = np.rint(big[i:i+h, 3*i:3*i+w] * 1023).astype(np.uint16)
            a = np.rint(warp216.nr_like(f.astype(np.float32) / 1023) * 1023).astype(np.uint16)
            pairs.append((f, a))
        yield 'motion', pairs, 1.
        if w == 643:
            yield 'motion', pairs, .5

    # Native 4K with smooth colour gradients and a known shift.
    x = np.arange(3840, dtype=np.int32)[None, :]
    y = np.arange(2160, dtype=np.int32)[:, None]
    base = 96 + (x + y) // 8
    f = np.stack((base + x // 44, base, base + y // 25), -1).astype(np.uint16)
    a = f - np.array([32, 23, 39], dtype=np.uint16)
    yield 'gradient', [(f, a)], 1.


def exercise(tmp, exe, name, pairs, strength):
    h, w = pairs[0][0].shape[:2]
    for i, (f, a) in enumerate(pairs):
        alpha = alpha_plane(h, w, i)
        assert np.unique(alpha).size == 4
        for tag, image, channel in (('giris', f, 3 - alpha), ('nr', a, alpha)):
            data = packet(image, channel)
            if exe:
                data.tofile(tmp / f'{tag}-{i:03d}.rgba')
        (tmp / f'cikis-{i:03d}.f16').unlink(missing_ok=True)
    if exe:
        # Match only. Mode 16 resets on i=3. The blank-settings check in the harness must bypass the guard.
        subprocess.run([exe, tmp, str(w), str(h), str(len(pairs)), '0', '0', '0', '0', '16', str(strength)],
                       cwd=tmp, check=True, timeout=900, stdout=subprocess.DEVNULL)

    before, after, changed, active, peak = 0, 0, 0, 0, 0.
    for i, (frame, answer) in enumerate(pairs):
        alpha = alpha_plane(h, w, i)
        if exe:
            output = np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(h, w, 4)
            assert np.isfinite(output).all()
            got_alpha = output[..., 3]
        else:
            got_alpha = (alpha.astype(np.float32) / 3).astype(np.float16)
        np.testing.assert_array_equal(np.rint(got_alpha.astype(np.float32) * 3), alpha)
        expected = gpu_ref.integer_match(frame, answer, strength)
        assert expected.dtype == np.int32 and 0 <= expected.min() <= expected.max() <= 1023
        shift = expected[0, 0] - answer[0, 0]
        for c in range(3):
            f, a = frame[..., c], answer[..., c]
            if (f <= a).any() and (f >= a).any():
                assert shift[c] == 0, (name, i, c, shift)
            elif strength == 1.:
                assert shift[c] != 0, (name, i, c, shift)
        if name == 'uneven':
            known = {1.: [3, -5, 7], .5: [2, -2, 4], .75: [2, -4, 5]}[strength]
            np.testing.assert_array_equal(shift, np.array(known) * (-1)**i)
        if name == 'mixed':
            np.testing.assert_array_equal(shift, np.roll([0, 0, 1], i))
        if name in ('gray', 'colour', 'frozen'):
            assert not shift.any()
        if name in ('low-bits', 'oscillation', 'gradient', 'endpoints'):
            np.testing.assert_array_equal(expected, frame)
        active += int(shift.any())
        changed += np.count_nonzero(shift) * w * h

        # Use strips with one row of overlap so vertical edges across strip boundaries are checked too.
        for start in range(0, h, 128):
            rows = slice(max(0, start - 1), start + 128)
            codes = expected[rows]
            if exe:
                got = output[rows, :, :3].astype(np.float32)
            else:
                # Emulate FP16 truncation toward zero on the non-negative reference.
                ref = codes.astype(np.float32) / 1023
                half = ref.astype(np.float16)
                got = np.where(half > ref, np.nextafter(half, np.float16(-np.inf)), half).astype(np.float32)
            projected = np.rint(got * 1023).astype(np.int32)
            np.testing.assert_array_equal(projected, codes, err_msg=f'{name} frame {i} at row {start}')
            peak = max(peak, float(np.abs(got * 1023 - codes).max()))
            original, target = answer[rows].astype(np.int32), frame[rows].astype(np.int32)
            assert np.all(projected - original == shift)
            assert np.all(projected >= np.minimum(original, target))
            assert np.all(projected <= np.maximum(original, target))
            for axis in (0, 1):
                np.testing.assert_array_equal(np.diff(projected, axis=axis), np.diff(original, axis=axis))
            fresh = slice(int(start > 0), None)
            before += np.abs(original[fresh] - target[fresh]).sum(dtype=np.int64)
            after += np.abs(projected[fresh] - target[fresh]).sum(dtype=np.int64)

    n = len(pairs) * w * h * 3
    assert (after < before) if changed else (after == before)
    detail = 'WARP' if exe else 'CPU projection only'
    print(f'PASS RGB10 {name} {w}x{h} x{len(pairs)} strength={strength}, '
          f'mean RGB error {before/n:.4f} -> {after/n:.4f} codes, active frames {active}/{len(pairs)}, '
          f'changed channels {changed}/{n}, FP16 peak {peak:.5f} codes before rounding, {detail}', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cpu', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        src = harness()
        exe = None if args.cpu else compile_harness(tmp, src)
        for case in cases():
            exercise(tmp, exe, *case)


if __name__ == '__main__':
    main()
