"""One fresh NR evaluation plus a local residual regressor. Pure NumPy inference."""

import json
from pathlib import Path
import numpy as np


def features(src, first, width):
    if src.shape != first.shape or src.ndim != 3 or src.shape[2] != 3 or not src.size:
        raise ValueError("expected matching H,W,3 inputs")
    for x in (src, first):
        if x.dtype != np.float32 or not (x.min() >= 0 and x.max() <= 1):
            raise ValueError("expected finite float32 RGB in [0,1]")
    d = first - src
    groups = [(first - 0.45) * 2, d * 16]
    if width == 15:
        # Axis neighbors only. No extra history, confidence buffer or optical flow.
        def cross(x, r):
            a = np.pad(x, ((r, r), (r, r), (0, 0)), mode="edge")
            return (
                a[: -2 * r, r:-r]
                + a[2 * r :, r:-r]
                + a[r:-r, : -2 * r]
                + a[r:-r, 2 * r :]
            ) * 0.25

        groups += [
            (cross(d, 1) - d) * 32,
            (cross(d, 4) - d) * 16,
            (first - cross(first, 1)) * 6,
        ]
    elif width != 6:
        raise ValueError("unknown feature layout")
    return np.concatenate(groups, axis=-1)


def predict(src, first, model):
    """Predict P2 from current SDR source and P1, without teacher or time state."""
    w, b, v, c = (np.asarray(model[k], dtype=np.float32) for k in ("w", "b", "v", "c"))
    x = features(src, first, w.shape[0])
    y = np.maximum(x @ w + b, 0) @ v + c
    d = first - src
    # Uniform cap across channels. Exact fixed point when source equals P1.
    cap = 1.5 * np.max(np.abs(d), axis=-1, keepdims=True)
    return np.clip(first + np.clip(0.5 * d + y / 32, -cap, cap), 0, 1)


def load(path=None):
    path = Path(path) if path else Path(__file__).with_name("model.json")
    return json.loads(path.read_text(encoding="utf8"))


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(
        description="Input NPZ keys src and p1, normalized float32 HWC or THWC"
    )
    p.add_argument("pair")
    p.add_argument("out", help="output .npy file")
    p.add_argument("--model")
    args = p.parse_args()
    net = load(args.model)
    with np.load(args.pair, allow_pickle=False) as inp:
        src, p1 = inp["src"], inp["p1"]
    if src.shape != p1.shape:
        raise ValueError("mismatched pair")
    if src.ndim == 3:
        out = predict(src, p1, net)
    else:
        out = np.stack([predict(a, b, net) for a, b in zip(src, p1)])
    np.save(args.out, out, allow_pickle=False)
