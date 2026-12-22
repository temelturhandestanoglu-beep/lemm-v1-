"""Motion probes with a non-training background. No real game timeline or FG.

Take a 320x320 upper-left crop of a repo screenshot outside its menu. Trace an
integer-moving silhouette over that crop with sparse bright bars and a thin
static HUD. Compare each trajectory to its matched background replay.
"""

import numpy as np
import sys
import torch
import hashlib
import json
from pathlib import Path
from PIL import Image
from score import silver_arms
from dataset import Teacher, EXTRA
from score import evaluate
from metrics import excess


def simulate(net, backdrop, centers):
    y, x = np.ogrid[:320, :320]
    hud = ((y == 132) & (abs(x - 166) < 14)) | ((x == 166) & (abs(y - 132) < 14))
    frames = []
    first = []
    second = []
    active = []
    opened = []
    last = None
    for i, c in enumerate(centers):
        img = backdrop.copy()
        u = x - (c if c is not None else -100)
        shape = (
            (u * u + (y - 125) ** 2 < 39**2) | ((abs(u) < 45) & (y > 160) & (y < 236))
        ) & ~hud
        if c is None:
            shape.fill(False)
        img[shape] = [0.053, 0.075, 0.083]
        img[shape & ((u + 41) % 12 < 2)] = [0.56, 0.46, 0.35]
        img[hud] = [0.98, 0.99, 0.97]
        dx = c - last if last is not None and c is not None else 0

        def history(q):
            if not q:
                return None
            old = q[-1].copy()
            if dx:
                old[shape] = np.roll(old, dx, axis=1)[shape]
            return old

        first.append(net(img, history(first), i))
        second.append(net(first[-1], history(second), i))
        frames.append(img)
        opened.append(active[-1] & ~shape if active else np.zeros_like(shape))
        active.append(shape)
        last = c
    return tuple(map(np.stack, (frames, first, second, active, opened)))


def main():
    path = Path(sys.argv[2]) / "images" / "upsidedown.png"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == EXTRA["upsidedown"]
    bg = (
        np.asarray(Image.open(path).convert("RGB").crop((32, 32, 352, 352)), dtype="f")
        / 255
    )
    torch.set_num_threads(6)
    silver = "--silver" in sys.argv[4:]
    net = Teacher(sys.argv[1], silver)
    arms = silver_arms() if silver else None
    seq = {
        "slow": [119, 120, 121, 122, 123, 124, 125, 126, 127, 128, 129, 130],
        "reverse": [78, 102, 126, 150, 174, 198, 174, 150, 126, 102, 78, 78],
    }
    control = simulate(net, bg, [None] * 12)
    base, _ = evaluate(*control[:3], arms=arms)
    result = {}
    for key, centers in seq.items():
        trial = simulate(net, bg, centers)
        mask = trial[4]
        assert np.array_equal(trial[0][mask], control[0][mask])
        out, table = evaluate(*trial[:3], mask, arms=arms)
        for name, v in out.items():
            table[name].update(excess(v, base[name], trial[2], control[2], mask))
        result[key] = dict(xs=centers, selected_pixels=int(mask.sum()), quality=table)
        print(
            key,
            [
                (n, round(r["revealed_mae"], 3), round(r["excess_mae"], 3))
                for n, r in table.items()
            ],
            flush=True,
        )
    Path(sys.argv[3]).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
