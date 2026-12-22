"""Train only from the fixed allow-list. Never read test or motion during selection."""

import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from dataset import TRAIN, VALID
from student import features, predict
from metrics import quality

SEED = 2171222
# Architecture -> hidden layer width. Two controls plus a wider spatial variant.
CANDIDATES = [(6, 12), (15, 16), (15, 32)]


def rows(root, split):
    ids = (
        [f"{k}_{i}" for k in TRAIN for i in range(4)] + [f"disks_{i}" for i in range(8)]
        if split == "train"
        else [f"{k}_{i}" for k in VALID for i in range(2)]
    )
    for name in ids:
        with np.load(root / split / (name + ".npz"), allow_pickle=False) as data:
            yield name, tuple(data[k][0] for k in ("src", "p1", "p2"))


def training(root):
    # Fixed random 4x4 patches. Retain local error on detail and local color.
    rng = np.random.default_rng(SEED)
    batches = []
    for name, (a, b, c) in rows(root, "train"):
        block = np.concatenate([features(a, b, 15), (c - b) * 32], axis=-1)
        h, w = a.shape[:2]
        y = rng.integers(0, h - 3, (768, 1, 1)) + np.arange(4)[None, :, None]
        x = rng.integers(0, w - 3, (768, 1, 1)) + np.arange(4)[None, None, :]
        batches.append(block[y, x])
    return torch.from_numpy(np.concatenate(batches))


def fit(data, n, h, steps=1800):
    torch.manual_seed(SEED)
    net = nn.Sequential(nn.Linear(n, h), nn.ReLU(), nn.Linear(h, 3))
    opt = torch.optim.AdamW(net.parameters(), lr=0.007, weight_decay=0.001)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps, eta_min=0.0003)
    for _ in range(steps):
        sample = data[torch.randint(len(data), (192,))]
        d = sample[..., 3:6] * 2
        cap = d.abs().amax(-1, keepdim=True) * 1.5
        pred = torch.clamp(0.5 * d + net(sample[..., :n]), -cap, cap)
        err = pred - sample[..., 15:]
        loss = (
            torch.sqrt(err.square() + 0.0025).mean()
            + 0.22 * err.mean((1, 2)).abs().mean()
            + 0.10 * (err.diff(dim=1).abs().mean() + err.diff(dim=2).abs().mean())
        )
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        scheduler.step()
    return dict(
        w=net[0].weight.T.tolist(),
        b=net[0].bias.tolist(),
        v=net[2].weight.T.tolist(),
        c=net[2].bias.tolist(),
    )


def val_score(root, model):
    scores = []
    for name, (a, b, c) in rows(root, "valid"):
        q = quality(predict(a, b, model)[None], c[None])
        bias = np.mean([abs(q["bias_" + k]) for k in "rgb"])
        scores.append(q["mae"] + 0.30 * q["grad_mae"] + 0.25 * bias + 0.10 * q["p95"])
    return float(np.mean(scores))


def dump(path, obj):
    path.write_text(
        json.dumps(obj, allow_nan=False, separators=(",", ":")) + "\n", encoding="utf8"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    args.out.mkdir(exist_ok=True, parents=True)
    data = training(args.data)
    # Strong one-coefficient control. Weighted median minimizes preclip RGB L1.
    d = data[..., 3:6].contiguous().numpy().ravel() * 2
    t = data[..., 15:].contiguous().numpy().ravel()
    ok = np.abs(d) > 1e-7
    ratios = t[ok] / d[ok]
    ix = ratios.argsort()
    cum = np.abs(d[ok][ix]).cumsum(dtype=np.float64)
    k = float(ratios[ix[np.searchsorted(cum, cum[-1] / 2)]])
    report = dict(seed=SEED, fit_pixels=int(len(data) * 16), scalar=k, validation={})
    models = {}
    for n, h in CANDIDATES:
        model = fit(data, n, h)
        name = f"m{n}x{h}"
        models[name] = model
        dump(args.out / (name + ".json"), model)
        score = val_score(args.data, model)
        report["validation"][name] = dict(
            score=score, parameters=n * h + 4 * h + 3, mac=(n + 3) * h
        )
        print(name, score, flush=True)
    # Smallest MAC count within 1% of best validation loss.
    v = report["validation"]
    best = min(q["score"] for q in v.values())
    winner = min(
        (k for k in v if v[k]["score"] <= 1.01 * best), key=lambda k: v[k]["mac"]
    )
    report["chosen"] = winner
    dump(args.out / "model.json", models[winner])
    report["model_sha256"] = hashlib.sha256(
        (args.out / "model.json").read_bytes()
    ).hexdigest()
    dump(args.out / "fit.json", report)
    print(report)


if __name__ == "__main__":
    main()
