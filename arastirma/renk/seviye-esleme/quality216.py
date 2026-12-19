"""Reproduce the rejection of two local tone-matching candidates. CPU only, NumPy only.

Run python -I -B arastirma/renk/seviye-esleme/quality216.py [--summary].
The script fails if it cannot reproduce the reasons for rejection. These are research
candidates, not the production shader. Pairs, sharpening and camera displacement are
synthetic. The standalone fine_detail check also accepts a separate production function.
"""
import argparse
from contextlib import nullcontext, redirect_stdout
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab_ref216 as ref  # noqa: E402


def local_dc(f, a, strength=1.):
    # The smallest common signed bias in a 3x3 neighbourhood. Both sides of a
    # thin line see the same extrema, but the next pixel can see a different set.
    def window(image, offsets):
        padded = np.pad(image, ((1, 1), (1, 1), (0, 0)), mode='edge')
        h, w = image.shape[:2]
        return [padded[j:j+h, i:i+w] for j, i in offsets]

    delta = np.rint((f - a) * 255)
    samples = window(delta, [(j, i) for j in range(3) for i in range(3)])
    common = np.maximum(0, np.minimum.reduce(samples)) + np.minimum(0, np.maximum.reduce(samples))
    cross = window(np.rint(f * 255), [(1, 1), (0, 1), (1, 0), (2, 1), (1, 2)])
    protect = (np.maximum.reduce(cross) - np.minimum.reduce(cross)).max(-1, keepdims=True) > 16
    return a + np.where(protect, 0, np.rint(common * strength)) / 255


def next_frame(candidate, f, a, previous=None):
    if candidate is ref.level_match_gpu:
        history = ref.cells(ref.grid(f, a), previous)
        return ref.apply(f, a, history), history
    return candidate(f, a), None


def solid(value, side=192):
    return np.full((side, side, 3), value, np.float32) / 255


def codes(image):
    assert np.isfinite(image).all() and image.min() >= 0 and image.max() <= 1
    return np.rint(image.astype(np.float16).astype(np.float32) * 255).astype(np.int16)


def recover(candidate):
    # Flat foreground gives way to patterned detail. Only 18% of the frame changes,
    # so deliberately carry the grid across the transition instead of resetting it.
    frame = solid(100, 320)
    answer = frame.copy()
    answer[64:256, 64:256] = 90 / 255
    _, history = next_frame(candidate, frame, answer)
    y, x = np.indices(frame.shape[:2])
    patch = (x >= 64) & (x < 256) & (y >= 64) & (y < 256)
    frame[patch & ((x // 2 + y // 2) % 2 == 1)] = 125 / 255
    target = codes(frame)
    peaks = []
    for _ in range(12):
        restored, history = next_frame(candidate, frame, frame, history)
        peaks.append(int(np.abs(codes(restored) - target).max()))
    print('Sparse history, current NR equals source. Peak error by frame:', peaks)
    return max(peaks)


def boundary(candidate, name, f, a, protected):
    out = codes(candidate(f, a))
    assert np.all(codes(f)[protected] == codes(a)[protected])
    error = np.abs(out - codes(f)).max(-1)
    changed = (error > 0) & protected
    count = np.count_nonzero(changed)
    width = np.count_nonzero(changed.any(0))
    raw = np.abs(codes(a) - codes(f)).max(-1)[~protected].mean()
    corrected = error[~protected].mean()
    peak = error[protected].max()
    print(f'{name}: protected changes {count}/{protected.sum()}, {width} columns, peak {peak}, '
          f'other side mean max-channel error {raw:.3f} -> {corrected:.3f}')
    assert corrected < raw * .55, name  # A disabled correction would also preserve the protected pixels.
    return int(peak)


def neighbours(candidate):
    y, x = np.indices((192, 192))
    f = solid(120)
    a = f.copy()
    a[:, :96, 0] = 140 / 255
    yield boundary(candidate, 'Red shift on grey', f, a, x >= 96)

    # The 32x32 skin-coloured patch and its grey surround have almost equal OKLab lightness.
    face = (x >= 80) & (x < 112) & (y >= 80) & (y < 112)
    f, a = solid(153), solid((140, 165, 155))
    f[face] = a[face] = np.array((194, 139, 112), np.float32) / 255
    yield boundary(candidate, 'Skin patch 32x32', f, a, face)

    # A dark textured material against flat lifted fog. NR only crushed the flat region.
    f, a = solid(24), solid(14)
    f[:, 96:] = np.where(((x[:, 96:] // 2 + y[:, 96:] // 2) & 1)[..., None], 34, 24) / 255
    a[:, 96:] = f[:, 96:]
    yield boundary(candidate, 'Dark texture', f, a, x >= 96)


def alternating(candidate):
    # Opposite answers for the SAME source. A single-channel inversion can be quite
    # small in OKLab even when the equivalent RGB8 error is large.
    worst = 0
    count = 0
    for colour in ((24, 24, 24), (164, 95, 64), (215, 220, 224), (52, 198, 104)):
        f = solid(colour, 96)
        for drift in ((12, -10, 8), (14, 0, 0), (-9, -9, -9), (0, 0, 11)):
            history = None
            for sign in (1, -1, 1, -1, 0):
                a = f + sign * np.array(drift, np.float32) / 255
                out, history = next_frame(candidate, f, a, history)
                error = np.abs(codes(out) - codes(f))
                worst = max(worst, int(error.max()))
                count += 1
    print(f'Opposite direction: {count} frames across shadow, skin, highlight and green, peak error {worst}')
    return worst


def dark_texture(candidate):
    # No nearby flat region can supply a correction. Both brightened and darkened
    # answers should recover the imposed DC offset without wiping out the texture.
    y, x = np.indices((144, 256))
    check = (x // 2 + y // 2) & 1
    errors, contrasts = [], []
    for floor in (10, 14, 16, 21, 24, 32):
        gray = (floor + 16 * check).astype(np.float32)
        f = np.repeat(gray[..., None], 3, -1) / 255
        for shift in (-6, 6):
            out = codes(candidate(f, f + shift / 255))
            errors.append(np.abs(out - codes(f)).mean())
            contrasts.append((out[check == 1].mean() - out[check == 0].mean()) / 16)
    print(f'Independent dark texture: {len(errors)} trials, MAE 6 -> {np.mean(errors):.4f}, '
          f'worst MAE {max(errors):.4f}, contrast ratios {min(contrasts):.4f}..{max(contrasts):.4f}')
    return max(errors), max(abs(1 - ratio) for ratio in contrasts)


def fine_detail(apply_fn=None):
    """apply_fn(source, answer, strength) accepts and returns float32 sRGB in [0, 1]."""
    if apply_fn is None:
        apply_fn = ref.level_match_gpu
    # Include sub-luma chroma, both polarities and 1-code detail over a larger DC shift.
    # Check the *signed* RGB8 step on each individual edge, not just average sharpness.
    y, x = np.indices((65, 97))
    patterns = [('point', (y == 32) & (x == 48)), ('vertical', x == 32), ('horizontal', y == 31),
                ('diagonal', x == y + 16), ('stripes', x % 2 == 0), ('checker', (x + y) % 2 == 0)]
    trials = edges = changed = erased = worst = extra = 0
    for name, mask in patterns:
        for level, shift, signal in [(24, -6, (1, 1, 1)), (128, 0, (0, 0, 1)),
                                     (128, 8, (3, -1, 0)), (218, 6, (-2, -2, -2))]:
            signal = np.asarray(signal, np.float32)
            feature = mask[..., None] * signal
            answer = (level + shift + feature) / 255
            reference = codes(answer)
            steps = [np.diff(reference, axis=axis) for axis in (0, 1)]
            for generated in (True, False):
                source = np.full_like(answer, level / 255) if generated else (level + feature) / 255
                for strength in (.5, 1.):
                    out = codes(apply_fn(source, answer, strength))
                    assert out.shape == reference.shape
                    trials += 1
                    for axis, step in enumerate(steps):
                        result = np.diff(out, axis=axis)
                        error = np.abs(result - step).max(-1)
                        active = np.any(step != 0, -1)
                        edges += active.sum()
                        changed += np.count_nonzero(active & (error > 0))
                        erased += np.count_nonzero(active & (result == 0).all(-1))
                        extra += np.count_nonzero(~active & (error > 0))
                        if active.any() and error[active].max() > worst:
                            worst = int(error[active].max())
                            print(f'Fine detail peak {worst} on {name}, {level=}, {shift=}, '
                                  f'{generated=}, {strength=}')
    print(f'Fine detail: {trials} trials, signed RGB8 steps changed {changed}/{edges}, '
          f'erased {erased}, peak {worst}, new edges in flat areas {extra}')
    return int(changed), int(extra), worst


def synthetic(h, w):
    # Sky, fog, walls, a warm low-contrast patch, dark material, railings and a bright label.
    y, x = np.indices((h, w), dtype=np.float32)
    fog = 24 + 7 * np.sin(.027 * x + .046 * y)
    bright = 215 + 17 * np.cos(.025 * x) - .19 * y
    plaster = 115 + 30 * np.sin(.041 * x) + 10 * np.cos(.082 * y)
    noise = np.random.default_rng(216).normal(0, 1, (h, w)).astype(np.float32)
    base = np.where(y < 60 + 22 * np.cos(x / 35), bright, np.where(y < 147, plaster, fog))
    base += np.where((x > 166) & (y > 80), 7, 1) * noise
    rgb = np.stack([base * .95, base, base * 1.03], -1)
    rgb[87:119, 82:114] = (194, 139, 112)
    rgb[(x % 28 < 3) & (y > 105) & (y < 175)] = (34, 39, 42)
    rgb[116:119, 14:110] = (247, 242, 210)
    f = np.rint(np.clip(rgb, 0, 255)).astype(np.float32)
    bias = np.clip(f.mean(-1, keepdims=True) / 255, 0, 1)
    soft = .85 * f + .15 * f.mean(-1, keepdims=True) - (5 + 4 * bias)
    padded = np.pad(soft, ((1, 1), (1, 1), (0, 0)), mode='edge')
    blur = sum(padded[y:y+h, x:x+w] for y in range(3) for x in range(3)) / 9
    sharp = soft + .5 * (soft - blur)
    return tuple(np.rint(np.clip(c, 0, 255)).astype(np.float32) / 255 for c in (f, soft, sharp))


def detail(candidate, images):
    # Projection of the *injected* unsharp detail in OKLab L, as in sim.detail_kept2.
    # Also inspect hard source edges separately, so large flat regions cannot hide a lost contour.
    f, soft, sharp = images
    filtered = [candidate(f, a) for a in (soft, sharp)]
    lf, ls, la, os, oa = (ref.lab(ref.s2l(image))[..., 0] for image in (f, soft, sharp, *filtered))
    before, after = la - ls, oa - os
    edge = np.abs(np.diff(lf, axis=1, prepend=lf[:, :1])) > .10
    for where, mask in [('all', np.ones_like(edge)), ('edges', edge), ('dark', lf < .3),
                        ('mid', (.3 <= lf) & (lf < .7)), ('bright', lf >= .7)]:
        x, y = before[mask].astype(np.float64), after[mask].astype(np.float64)
        kept = (x * y).sum() / (x * x).sum()
        print(f'Unsharp {where} n={len(x)} projection={kept:.5f}')
        yield kept
    # A method can retain a sharpening residual while reducing overall edge contrast.
    # Independently compare gradient magnitudes across both horizontal and vertical boundaries.
    gradients = [np.concatenate([np.diff(light, axis=i).ravel() for i in (0, 1)]) for light in (lf, la, oa)]
    hard = np.abs(gradients[0]) > .10
    raw, result = [np.abs(g[hard]).mean(dtype=np.float64) for g in gradients[1:]]
    print(f'Hard edge contrast n={hard.sum()}: OKLab L gradient {raw:.5f} -> {result:.5f}, ratio={result/raw:.5f}')
    assert .975 < result / raw < 1.025, ('edge contrast', raw, result)
    # Do not trade a low global mean for concentrated new local errors.
    increase = np.abs(codes(filtered[-1]) - codes(f)) - np.abs(codes(sharp) - codes(f))
    print(f'Unsharp local error increased at {(increase > 0).any(-1).sum()} pixels, peak {increase.max()}')
    assert increase.max() <= 0, 'RGB8 channel drift increased'


def pan(candidate, images, dy, dx):
    # Crop one fixed scene/answer rather than regenerating an answer in screen coordinates.
    # Compare changes of the correction at the SAME visible surface points across frames.
    f, _, a = images
    h, w = 181, 323
    steps = [0, 1, 2, 3, 4, 3, 2, 1, 0]
    history = prev = None
    deltas = []
    raw = result = 0.
    for i, offset in enumerate(steps):
        top, left = dy * offset, dx * offset
        crop = np.s_[top:top+h, left:left+w]
        source, answer = f[crop], a[crop]
        out, history = next_frame(candidate, source, answer, history)
        raw += np.abs(answer - source).mean(dtype=np.float64)
        result += np.abs(out - source).mean(dtype=np.float64)
        correction = (out - answer) * 255
        if prev is not None:
            sign = offset - steps[i - 1]
            here = correction[26:h-26, 26:w-26]
            prior = prev[26+sign*dy:h-26+sign*dy, 26+sign*dx:w-26+sign*dx]
            deltas.append(np.abs(here - prior).max(-1))
        prev = correction
    p99, p999, peak = np.percentile(deltas, [99, 99.9, 100])
    print(f'Pan/reverse {dx}x{dy} px per frame, mean RGB error {raw*255/len(steps):.4f} -> '
          f'{result*255/len(steps):.4f}, correction changes p99={p99:.4f} p99.9={p999:.4f} max={peak:.4f}')
    assert result < raw * .60, (dx, dy, result, raw)
    return p99


def evaluate(candidate):
    peaks = [recover(candidate), *neighbours(candidate)]
    reversal = alternating(candidate)
    dark, loss = dark_texture(candidate)
    fine = fine_detail(candidate)
    images = synthetic(241, 411)
    kept = list(detail(candidate, images))
    motion = [pan(candidate, images, 1, 3), pan(candidate, images, 9, 17)]
    assert max(peaks) == 0, ('NR already matches source', peaks)
    assert reversal <= 1, ('opposite shifts', reversal)
    assert dark <= 1.6 and loss <= .18, ('dark texture', dark, loss)
    assert min(kept) > .95 and max(kept) < 1.05, ('injected detail', kept)
    assert motion[0] < .35 and motion[1] < .65, ('p99 change in correction', motion)
    return fine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--summary', action='store_true')
    args = parser.parse_args()
    for name, candidate in [('OKLab + envelope', ref.level_match_gpu), ('Local 3x3 DC', local_dc)]:
        with redirect_stdout(None) if args.summary else nullcontext():
            changed, extra, worst = evaluate(candidate)
        if candidate is local_dc:
            assert changed == worst == 0 and extra > 0, 'Expected new edges beside thin details'
        else:
            assert changed > 0 and worst >= 1, 'Expected changed microcontrast'
        print(f'REJECT {name}: changed RGB8 steps {changed}, peak {worst}, new edges {extra}')


if __name__ == '__main__':
    main()
