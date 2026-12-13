"""Time CPU stages individually on resident F5 data. No GPU or game time is inferred."""
import argparse
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bolgesel_olcum as r  # noqa: E402

b, n = r.b, r.n


def summary(times):
    return dict(n=len(times), median_us=float(np.median(times)), p95_us=float(np.percentile(times, 95)))


def time_images(frames, fields, lib):
    h, w = frames.shape[1:]
    xy = b.grid(h, w)
    frames, fields = frames.astype('f'), fields.astype('f')
    seed = n.odak_piksel(w, 70)*1.15
    durations = dict(sample=[], solve=[], project=[], decide=[], ransac=[])
    for trial in range(4):
        focal = ref = seed
        rng = np.random.default_rng(1)
        old = np.zeros((h, w), bool)
        for t, flow in enumerate(fields[1:], 1):
            start = time.perf_counter_ns()
            samples = lib.sample(flow)
            sampled = time.perf_counter_ns()
            model = lib.solve(samples, w, focal)
            solved = time.perf_counter_ns()
            if model is None:
                raise ValueError('Use a complete successful fit sequence to time the dense stages')
            camera = b.project(model, xy).astype('<f2').astype('f')
            projected = time.perf_counter_ns()
            _, _, old, _ = b.decide(frames[t-1], frames[t], xy, flow, camera, model[10], old)
            decided = time.perf_counter_ns()
            robust, _ = b.ransac_camera(flow, rng, ref)
            end = time.perf_counter_ns()
            focal, ref = model[9], seed if robust is None else math.exp(robust[6])
            if trial:
                stamps = [start, sampled, solved, projected, decided, end]
                for k, name in enumerate(durations):
                    durations[name].append((stamps[k+1]-stamps[k])/1000)
    return {k: summary(v) for k, v in durations.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('library', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    lib = b.CameraFit(args.library)
    report = dict(solver={}, detail={})
    for name in r.SCENES:
        file = args.data / ('motion-720.npz' if name == '720p' else name+'.npz')
        with np.load(file, allow_pickle=False) as data:
            fields = data['flow']
            report['solver'][name] = r.benchmark(lib, fields, repeat=40)
            if name in ('fast', '720p'):
                report['detail'][name] = time_images(data['frames'], fields, lib)
    args.output.write_text(json.dumps(report, allow_nan=False, indent=2)+'\n', encoding='utf-8')
