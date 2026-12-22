"""New holdout after the shared-gain alternative was fixed. No fitting."""

from pathlib import Path
import sys
import json
import numpy as np
import torch
from PIL import Image, ImageOps
from skimage import data
import matplotlib
from score import silver_arms
from dataset import Teacher, generate
from score import read, evaluate, mean_rows


def additional():
    folder = Path(matplotlib.get_data_path()) / "sample_data"
    # Four source families, same framing at working sizes 320 and 640.
    for name, image in [
        ("portrait", Image.open(folder / "grace_hopper.jpg")),
        ("moon", Image.fromarray(data.moon())),
        ("horse", Image.fromarray(data.horse())),
        ("palette", Image.open(Path(data.data_dir) / "color.png")),
    ]:
        rgb = image.convert("RGB")
        for size in [320, 640]:
            im = ImageOps.fit(rgb, (size, size), method=Image.Resampling.LANCZOS)
            yield name, size, np.array(im, dtype="f")[None] / 255


def state_ablation(net, root):
    # Same student inputs, same noise, same identity warp. Only P2 history changes.
    # Artificial state intervention, NOT a naturally occurring pair of playbacks.
    obj = read(root / "motion/object.npz")
    wall = read(root / "motion/wall.npz")
    current = wall[1][6]
    old1 = wall[2][5]
    old2 = obj[2][5]
    ref = net(current, old1, 6)
    alt = net(current, old2, 6)
    assert np.array_equal(ref, wall[2][6]), "check CPU reproducibility"
    diff = abs(alt - ref) * 255
    return dict(
        frame_mae=float(diff.mean()),
        mask_mae=float(diff[obj[3][6]].mean()),
        worst_channel=float(diff.max()),
        half_mask_mae_lower_bound=float(diff[obj[3][6]].mean() / 2),
    )


if __name__ == "__main__":
    torch.set_num_threads(6)
    silver = "--silver" in sys.argv[4:]
    net = Teacher(sys.argv[1], silver)
    arms = silver_arms() if silver else None
    root = Path(sys.argv[2])
    output = Path(sys.argv[3])
    results = {"cases": {}, "avg": {}, "state": state_ablation(net, root)}
    print("matched P1", results["state"], flush=True)
    for name, size, x in additional():
        d = generate(net, x, None)
        _, q = evaluate(x, d["p1"], d["p2"], arms=arms)
        print(name, size, [round(v["mae"], 4) for v in q.values()], flush=True)
        results["cases"][f"{name}_{size}"] = q
    for s in ["320", "640"]:
        results["avg"][s] = mean_rows(
            [v for k, v in results["cases"].items() if k.endswith(s)]
        )
    output.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")
