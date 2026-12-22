"""CPU timing ONLY. Sequential stage timings, not hardware FPS or latency."""

import argparse
import time
from pathlib import Path
import json
import numpy as np
import torch
from dataset import Teacher
from gain import adaptive
from student import predict, load


def main():
    p = argparse.ArgumentParser()
    p.add_argument("weights")
    p.add_argument("data", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--silver", action="store_true")
    args = p.parse_args()
    folder = Path(__file__).resolve().parent
    if args.silver:
        folder = folder / "large"
    torch.set_num_threads(6)
    net = Teacher(args.weights, args.silver)
    student = load(folder / "model.json")
    k = load(folder / "fit.json")["scalar"]

    def scalar(a, b):
        return (b + k * (b - a)).clip(0, 1)

    def nn(a, b):
        return predict(a, b, student)

    gains = load(folder / "gain.json")

    def shared(a, b):
        return adaptive(a, b, gains)

    def second(a, b):
        return net(b)

    cases = [scalar, nn, shared, second]
    samples = []
    for f in sorted((args.data / "test").glob("*.npz")):
        with np.load(f) as arr:
            samples.append(arr["src"][0])
    a = samples[0]
    for fn in cases:
        _ = fn(a, net(a))
    timer = time.perf_counter_ns
    result = []
    for i, a in enumerate(samples * 2):
        t = timer()
        b = net(a)
        row = {"first": (timer() - t) / 1e6}
        for j in range(len(cases)):
            fn = cases[(i + j) % len(cases)]
            t = timer()
            out = fn(a, b)
            row[fn.__name__] = (timer() - t) / 1e6
            assert out.shape == a.shape and np.isfinite(out).all()
        result.append(row)
    medians = {k: float(np.median([r[k] for r in result])) for k in result[0]}
    print(medians)
    args.output.write_text(
        json.dumps(
            dict(cpu_only=True, threads=6, median_ms=medians, raw_ms=result), indent=2
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
