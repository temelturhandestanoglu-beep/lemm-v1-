"""Freeze the bidirectional missing residual predictor on dynamic data only."""

import argparse, hashlib, json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from .scenes import scene, TRAIN, VALID, WARM, LENGTH
from .kernel import _params, _run
from weights import SILVER_SHA

ROOT = Path(__file__).resolve().parent
SEED = 227117
# width, fraction of the loss supervising final composition. Screen-only is a
# diagnostic: its target need not be a genuine missing pass, so never select it.
CONFIG = {
    "gain": (0, 0.0),
    "direct12": (12, 0.0),
    "joint12": (12, 0.40),
    "joint24": (24, 0.40),
    "screen12": (12, 1.0),
}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def read_data(root, split, ids):
    dest = root / split
    if {p.name for p in dest.glob("*.npz")} != {f"{k}.npz" for k in ids}:
        raise ValueError("unexpected training or selection sources")
    grouped = {"A": [], "B": []}
    hashes = {}
    for k in ids:
        path = dest / f"{k}.npz"
        c = scene(k)
        with np.load(path, allow_pickle=False) as f:
            if (
                not bool(f["mask_on"])
                or str(f["teacher"]) != SILVER_SHA
                or int(f["id"]) != k
            ):
                raise ValueError("teacher or mask mismatch")
            if any(not np.array_equal(a, f[name]) for name, a in c.items()):
                raise ValueError("unexpected sequence or geometry")
            x, p1, p2, m = c["x"], f["p1"], f["p2"], f["m"]
        hashes[k] = digest(b"".join(a.tobytes() for a in (x, p1, p2, m, c["age"])))
        for t in range(WARM, LENGTH):
            age = c["age"][t]
            roi = (age > 0) & (age <= 6)
            key = "AB"[t % 2]
            true = (p2[t] - p1[t]) if key == "A" else (p1[t] - x[t])
            a = np.concatenate([x[t], m[t], true, p2[t], age[..., None]], -1)[roi]
            if not np.isfinite(a).all() or a.dtype != np.float32:
                raise ValueError("invalid slice")
            grouped[key].append(a)
    return {k: np.concatenate(q) for k, q in grouped.items()}, hashes


def fit_branch(a, width, beta):
    if not width:
        x = a[:, 3:6].astype("f8")
        return dict(gain=float(np.sum(x * a[:, 6:9]) / np.sum(x * x)))
    torch.manual_seed(SEED)
    rows = torch.from_numpy(a)
    # Half the minibatch is from immediate changes. No model needs the age at runtime.
    fresh = torch.where(rows[:, 12] == 1)[0]
    model = nn.Sequential(nn.Linear(6, width), nn.ReLU(), nn.Linear(width, 3))
    opt = torch.optim.AdamW(model.parameters(), lr=0.006, weight_decay=0.002)
    steps = 1800
    lr = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps, eta_min=0.00025)

    def penalty(d):
        return torch.sqrt(d.square() + 0.0004).mean() + 0.7 * d.square().mean()

    for _ in range(steps):
        ids = torch.cat(
            [fresh[torch.randint(len(fresh), (384,))], torch.randint(len(rows), (384,))]
        )
        q = rows[ids]
        x = q[:, :3]
        m = q[:, 3:6]
        y = model(torch.cat([(x - 0.5) * 2, m * 16], 1))
        error = y - q[:, 6:9] * 16
        out_error = ((x + m + y / 16).clamp(0, 1) - q[:, 9:12]) * 16
        loss = (1 - beta) * penalty(error) + beta * penalty(out_error)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        lr.step()
    return dict(
        w=model[0].weight.T.tolist(),
        b=model[0].bias.tolist(),
        v=model[2].weight.T.tolist(),
        c=model[2].bias.tolist(),
    )


def validate(rows, net):
    out = {}

    def objective(d):
        return float(np.abs(d).mean() + 0.35 * np.mean(d * d) ** 0.5)

    for k, a in rows.items():
        x, m = a[:, :3], a[:, 3:6]
        pred = _run(x, m, net[k])
        missing = (pred - a[:, 6:9]) * 255
        display = ((x + m + pred).clip(0, 1) - a[:, 9:12]) * 255
        for name, mask in (("age1", a[:, 12] == 1), ("age2_6", a[:, 12] > 1)):
            out[k + "_" + name] = dict(
                delta=objective(missing[mask]), output=objective(display[mask])
            )
    return dict(
        score=float(np.mean([0.5 * (v["delta"] + v["output"]) for v in out.values()])),
        groups=out,
    )


def dump(path, obj):
    path.write_text(json.dumps(obj, allow_nan=False, separators=(",", ":")) + "\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train, tr = read_data(args.data, "train", TRAIN)
    valid, va = read_data(args.data, "valid", VALID)
    folder = args.out
    folder.mkdir(parents=True, exist_ok=True)
    report = dict(
        teacher=SILVER_SHA,
        mask_on=True,
        seed=SEED,
        train=tr,
        valid=va,
        validation={},
        config=CONFIG,
    )
    for split, d in (("train", train), ("valid", valid)):
        report[split + "_counts"] = {
            k: np.bincount(q[:, 12].astype(int), minlength=7)[1:].tolist()
            for k, q in d.items()
        }
    by_name = {}
    for name, config in CONFIG.items():
        raw = {key: fit_branch(a, *config) for key, a in train.items()}
        result = validate(valid, _params(raw))
        print(name, result["score"], flush=True)
        report["validation"][name] = result
        by_name[name] = raw
    eligible = [k for k, (_, b) in CONFIG.items() if b < 1]
    score = lambda name: report["validation"][name]["score"]
    best = min(map(score, eligible))
    chosen = min(
        [k for k in eligible if score(k) <= 1.01 * best],
        key=lambda k: (CONFIG[k][0], score(k)),
    )
    report["selected"] = chosen
    dump(folder / "models.json", by_name)
    kernel = (ROOT / "kernel.py").read_text()
    wrapper = (ROOT / "wrapper.txt").read_text()
    code = (
        kernel
        + "\n# Frozen "
        + chosen
        + "\n_SELECTED = _params("
        + repr(by_name[chosen])
        + ")\n"
        + wrapper
    )
    (folder / "tahmin.py").write_text(code)
    report["sha256"] = {
        k: digest((folder / k).read_bytes()) for k in ("models.json", "tahmin.py")
    }
    dump(folder / "freeze.json", report)
    print(chosen, report["train_counts"], report["valid_counts"])


if __name__ == "__main__":
    main()
