"""Compare one independent real S0 reset pair to an existing stock R0 capture."""

import argparse
import hashlib
from pathlib import Path

import numpy as np
import torch


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("weights", type=Path)
    p.add_argument("s0", type=Path)
    p.add_argument("stock", type=Path)
    args = p.parse_args()
    torch.set_num_threads(1)
    from alternating import blocked
    from alternating.capture import Masked

    blocked.install(64)
    net = Masked(args.weights)
    with np.load(args.s0, allow_pickle=False) as clips:
        assert str(clips["ad"][0]) == "witcher3"
        x = clips["x"][0, 0].astype("f4") / np.float32(255)
    assert x.shape == (384, 640, 3)
    a = net(x, None, 0)
    b = net(a, None, 0)
    ok = True
    with np.load(args.stock, allow_pickle=False) as rows:
        for name, predicted in [("a", a), ("b", b)]:
            expected = rows[name][0]
            assert expected.dtype == np.float16 and expected.shape == predicted.shape
            bits = predicted.astype("f2").view("u2")
            diff = int(np.count_nonzero(bits != expected.view("u2")))
            worst = float(np.max(np.abs(predicted - expected)))
            print(
                name, diff, bits.size, worst, hashlib.sha256(bits.tobytes()).hexdigest()
            )
            ok &= diff == 0 and worst == 0
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
