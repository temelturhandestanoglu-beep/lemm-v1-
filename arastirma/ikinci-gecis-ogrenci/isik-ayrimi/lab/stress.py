"""CPU-only stress test of raw gate.detect. Print per-scene and pooled CSV.

Run from project root: OPENBLAS_NUM_THREADS=1 python -B lab/stress.py
t=3..9 only. Counts are pixels, rates are fractions, undefined ratios are blank.
No training, network outputs, gate.track or candidate processing.
"""
import csv
import sys

import cv2
import numpy as np
from gate import detect
from holdout import KEYS, LENGTH, SIZE, scene


def _flow(c):
    # Renderer-side backward motion in native RGB pixels, including the camera.
    delta = np.diff(c['path'], axis=0, prepend=c['path'][:1])
    return np.where(c['fg'][..., None], -delta[:, 1, None, None],
                    -delta[:, 0, None, None]).astype('f')


def _resample(mv, factor, interpolation):
    # Area pool in pixel units. No vector scaling when restoring the original grid.
    t, h, w, _ = mv.shape
    small = mv.reshape(t, h // factor, factor, w // factor, factor, 2).mean((2, 4))
    return np.stack([cv2.resize(v, (w, h), interpolation=interpolation) for v in small])


def _zoom(source):
    # Static, continuous plane, no new surfaces. Backward projection contracts
    # by 1/1.1 per step. A block-constant approximation adds artificial MV edges.
    grid = np.indices((SIZE, SIZE), dtype='f')[::-1].transpose(1, 2, 0)
    centre = (SIZE - 1) * .5
    x = np.stack([cv2.remap(source, centre + (grid - centre) / 1.1**max(0, t - 2),
                            None, cv2.INTER_LINEAR) for t in range(LENGTH)])
    mv = np.zeros((*x.shape[:-1], 2), 'f')
    mv[3:] = (grid - centre) * (1 / 1.1 - 1)
    return x, mv


def _cases(k):
    c = scene(k)
    mv = _flow(c)
    yield 'exact', c['x'], mv, c
    # Same normalized draw for both amplitudes. With integer truth and nearest
    # rounding, noise < 0.5 px must leave the original addresses unchanged.
    noise = np.random.default_rng(20261222 + k + 1000).random(mv.shape, dtype='f') * 2 - 1
    noise[0] = 0
    for amplitude in (.45, .75):
        yield f'jitter_{amplitude}', c['x'], mv + amplitude * noise, c
    yield 'half_nearest', c['x'], _resample(mv, 2, cv2.INTER_NEAREST), c
    yield 'half_linear', c['x'], _resample(mv, 2, cv2.INTER_LINEAR), c

    c = scene(k, empty=True)
    mv = _flow(c)
    yield 'empty_lights', c['x'], mv, c
    yield 'empty_lights_jitter_0.75', c['x'], mv + .75 * noise, c
    x, mv = _zoom(c['x'][0])
    yield 'zoom', x, mv, None
    yield 'zoom_blocks32', x, _resample(mv, 32, cv2.INTER_NEAREST), None


def _counts(hit, labels):
    truth = labels['exposed'][3:] if labels is not None else np.zeros_like(hit)
    lights = labels['fast'][3:] if labels is not None else np.zeros_like(hit)
    assert not (truth & lights).any()
    return np.array([hit.size, truth.sum(), (hit & truth).sum(), (hit & ~truth).sum(),
                     lights.sum(), (hit & lights).sum()], dtype=np.int64)


def _row(case, key, counts):
    n, real, tp, fp, light, light_fp = map(int, counts)
    def rate(a, b):
        return f'{a / b:.8f}' if b else ''
    return [case, key, n, real, tp, fp, light, light_fp, rate(tp, tp + fp),
            rate(tp, real), rate(fp, n - real), rate(light_fp, light)]


def main():
    cv2.setNumThreads(1)
    output = csv.writer(sys.stdout, lineterminator='\n')
    output.writerow(['case', 'scene', 'pixels', 'positive', 'tp', 'fp', 'light', 'light_fp',
                     'precision', 'recall', 'fpr', 'light_fpr'])
    pooled = {}
    for k in KEYS:
        for case, x, mv, labels in _cases(k):
            assert x.dtype == mv.dtype == np.float32
            hit = detect(x, mv)
            assert hit.shape == x.shape[:3] and hit.dtype == np.bool_
            counts = _counts(hit[3:], labels)
            pooled.setdefault(case, np.zeros_like(counts))[:] += counts
            output.writerow(_row(case, k, counts))
    for case, counts in pooled.items():
        output.writerow(_row(case, 'all', counts))


if __name__ == '__main__':
    main()
