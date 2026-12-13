"""Reproducible offline scoring. The only estimator inputs are the 8-bit frames and raw F5."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bolgesel as b  # noqa: E402
import f5_karsilastir as old  # noqa: E402
import f5_sahneler as sim  # noqa: E402
import n3_prototip as n  # noqa: E402

SCENES = old.SCENES + sim.SCENES
KEYS = ('n', 'error', 'over4', 'new4', 'removed4', 'tracked', 'jumps', 'new', 'removed')


def inputs(folder, name):
    path = folder / ('motion-720.npz' if name == '720p' else name+'.npz')
    if name in old.SCENES:
        frames, f5, truth = old.load_scene(path, name)
        depth = [None]*len(truth)
    else:
        n.W, n.H = 480, 272
        images, truth, depth = sim.sequence(n, name)
        with np.load(path, allow_pickle=False) as data:
            frames, f5 = data['frames'], data['flow']
        if frames.dtype != np.uint8 or not np.array_equal(frames, images):
            raise ValueError(f'{name} WARP frame mismatch')
        if f5.shape != frames.shape+(2,) or f5.dtype != np.float16 or not np.isfinite(f5).all():
            raise ValueError('Invalid F5 archive')
    return frames, f5, truth, depth, hashlib.sha256(path.read_bytes()).hexdigest()


def masks(name, t, vis, obj, z, x):
    bg = (obj != 8) & (obj != -2)
    regions = dict(old.regions(name, t, vis, obj, x))
    regions['background'] = vis & bg
    if z is not None:
        regions.update(near=vis & bg & (z < 6), far=vis & bg & (z > 10))
    if name in ('hud', 'holdout'):
        regions['hud'] = vis & (obj == -2)
    return regions


def score(name, frames, raw, truth, depth, stream):
    h, w = frames.shape[1:]
    y, x = np.indices((h, w))
    last, summary, rows = {}, {}, []
    votes, old_votes = {}, {}
    for t, (outputs, info, masks_used) in enumerate(stream, 1):
        gt, vis, obj = truth[t-1]
        groups = masks(name, t, vis, obj, depth[t-1], x)
        if not np.array_equal(raw[t], outputs['F5']):
            raise ValueError('Modified F5 reference')
        sx, sy = x+raw[t, ..., 0], y+raw[t, ..., 1]
        groups['outside'] = vis & ((sx < 0) | (sx > w-1) | (sy < 0) | (sy > h-1))
        if last:
            u = np.clip(np.rint(np.nan_to_num(x+gt[..., 0])).astype(int), 0, w-1)
            v = np.clip(np.rint(np.nan_to_num(y+gt[..., 1])).astype(int), 0, h-1)
            common = vis & truth[t-2][1][v, u]
        else:
            common = np.zeros_like(vis)
        tracked = {key: mask & common for key, mask in groups.items()}
        step = dict(frame=t, fits=info, measurements={})
        # Ground truth is used only after selection, to track the same surface.
        for method, mask in masks_used.items():
            counts = votes.setdefault(method, dict(chosen=0, unscored=0, switches=0))
            counts['chosen'] += int((mask & vis).sum())
            counts['unscored'] += int((mask & ~vis).sum())
            if last:
                counts['switches'] += int((common & (mask != old_votes[method][v, u])).sum())
        old_votes = masks_used
        updated = {}
        for method, result in outputs.items():
            out = result.astype('<f2').astype('f')
            if not np.isfinite(out).all():
                raise ValueError(f'{name}: non-finite {method} frame {t}')
            delta = out-gt
            error = np.linalg.norm(delta, axis=-1)
            jumps = np.linalg.norm(delta-last[method][v, u], axis=-1) > 1 if last else common
            bad = error > 4
            if method == 'F5':
                baseline, baseline_bad = jumps, bad
            more, less = jumps & ~baseline, ~jumps & baseline
            new4, removed4 = bad & ~baseline_bad, ~bad & baseline_bad
            totals = summary.setdefault(method, {})
            for key, mask in groups.items():
                keep = tracked[key]
                row = (mask.sum(), error[mask].sum(dtype=float), (mask & bad).sum(), (mask & new4).sum(),
                       (mask & removed4).sum(), keep.sum(), (keep & jumps).sum(), (keep & more).sum(), (keep & less).sum())
                totals.setdefault(key, np.zeros(len(KEYS)))[:] += row
                if key == 'all':
                    step['measurements'][method] = [float(a) for a in row]
            updated[method] = delta
        rows.append(step)
        last = updated
    if len(rows) != len(truth):
        raise ValueError('Incomplete frame sequence')
    for method, by_area in summary.items():
        for key, values in by_area.items():
            record = {k: (float(v) if k == 'error' else int(v)) for k, v in zip(KEYS, values)}
            base = summary['F5'][key] if method != 'F5' else record
            if (record['jumps'] != base['jumps']+record['new']-record['removed']
                    or record['over4'] != base['over4']+record['new4']-record['removed4']):
                raise ValueError('Inconsistent threshold counts')
            by_area[key] = record
    return dict(scene=name, fields=KEYS, summary=summary, votes=votes, frames=rows)


def benchmark(lib, fields, repeat=15):
    # Isolated CPU wall time including the Python-to-C++ call. No GPU readback,
    # selection, per-pixel projection, file parsing or cold library initialization.
    w = fields.shape[2]
    samples = [lib.sample(raw) for raw in fields[1:]]
    seed = n.odak_piksel(w, 70)*1.15
    loop = []
    for i in range(repeat+1):
        focal = seed
        for s in samples:
            start = time.perf_counter_ns()
            r = lib.solve(s, w, focal)
            elapsed = time.perf_counter_ns()-start
            if i:
                loop.append(elapsed/1000)
            focal = seed if r is None else r[9]
    return dict(n=len(loop), median_us=float(np.median(loop)), p95_us=float(np.percentile(loop, 95)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('library', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--scenes', nargs='+', choices=SCENES, default=SCENES)
    parser.add_argument('--seed', type=int, default=1)
    args = parser.parse_args()
    lib = b.CameraFit(args.library)
    args.output.mkdir(exist_ok=True, parents=True)
    for scene in args.scenes:
        frames, flow, truth, z, digest = inputs(args.data, scene)
        stream = b.candidates(frames, flow, lib, seed=args.seed)
        result = score(scene, frames, flow, truth, z, stream)
        result.update(sha256=digest, seed=args.seed, solver=benchmark(lib, flow))
        path = args.output / f'{scene}-{args.seed}.json'
        path.write_text(json.dumps(result, allow_nan=False)+'\n', encoding='utf-8')
        print(scene, path, flush=True)


if __name__ == '__main__':
    main()
