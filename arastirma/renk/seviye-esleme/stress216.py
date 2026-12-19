"""Synthetic CPU tests. Run with python -I -B arastirma/renk/seviye-esleme/stress216.py (NumPy)."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu_ref  # noqa: E402
import warp216  # noqa: E402


def scores(frame, answer, cells, strength):
    # Simulate a round-to-nearest half target then UNORM8. Report both the average
    # channel error and pixels where the largest absolute channel error gets worse.
    totals = np.zeros(2)
    hist = np.zeros(511, dtype=np.int64)
    for rows, out in warp216.stripes(frame, answer, cells, strength):
        assert np.isfinite(out).all()
        rgb = np.rint(np.clip(out.astype(np.float16).astype(np.float32), 0, 1) * 255)
        reference = np.rint(frame[rows] * 255)
        before = np.abs(np.rint(answer[rows] * 255) - reference)
        after = np.abs(rgb - reference)
        totals += [before.sum(dtype=np.float64), after.sum(dtype=np.float64)]
        change = (after.max(axis=2) - before.max(axis=2)).astype(int)
        hist += np.bincount((change + 255).ravel(), minlength=511)
    assert hist.sum() * 3 == frame.size
    raw, clean = totals / frame.size
    return raw, clean, 100 * hist[256:].sum() / hist.sum(), np.nonzero(hist)[0][-1] - 255


def main():
    warp216.group_addresses()
    rng = np.random.default_rng(19122026)
    count = 0
    for h, w in ((1, 1), (3, 5), (31, 32), (32, 31), (33, 33), (65, 63), (169, 267), (367, 643),
                 (709, 1235), (1081, 1919), (1440, 2560), (2160, 3840)):
        frame = rng.integers(0, 256, (h, w, 3), dtype=np.uint8).astype(np.float32) / 255
        cells = gpu_ref.cells(gpu_ref.grid(frame, frame))
        assert np.all(cells[..., 1:] == 0)
        assert scores(frame, frame, cells, 1.) == (0, 0, 0, 0)
        count += h * w
    print(f'PASS identical frame/answer: {count} RGB8 pixels, 12 sizes')

    for rgb in ((24, 24, 24), (109, 102, 100), (226, 230, 238), (15, 215, 10), (235, 34, 222)):
        frame = np.full((317, 645, 3), rgb, np.float32) / 255
        low = np.clip(frame - 10 / 255., 0, 1)
        high = np.clip(frame + 10 / 255., 0, 1)
        prior = gpu_ref.cells(gpu_ref.grid(frame, high))
        grid = gpu_ref.grid(frame, low)
        raw, clean, *_ = scores(frame, low, gpu_ref.cells(grid), 1.)
        stale = scores(frame, low, gpu_ref.cells(grid, prior), 1.)[1]
        assert clean < min(stale, raw), (rgb, raw, clean, stale)
    print('PASS opposite shifts after reset: shadows, midtones, highlights, green, magenta')

    for h, w in ((1440, 2560), (2160, 3840)):
        f, a = (v.astype(np.float32) / 255 for v in warp216.sequence(h, w, 93, 1)[0])
        cells = gpu_ref.cells(gpu_ref.grid(f, a))
        last = None
        for strength in (.5, 1.):
            raw, clean, worse, peak = scores(f, a, cells, strength)
            print(f'{w}x{h} strength={strength} mean RGB error {raw:.5f} -> {clean:.5f}, '
                  f'worse max-channel error on {worse:.4f}% of pixels, peak increase {peak} codes')
            assert clean < (raw if last is None else last)
            last = clean


if __name__ == '__main__':
    main()
