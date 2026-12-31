"""Dev-only A5 diagnostics. Prune a frozen A1 without any fitting or candidate selection."""

import argparse
import json
from pathlib import Path
import struct
import time
import uuid

import numpy as np
import torch
from torch.nn import functional as F

from data.scenes import recipes
from model.net import SHAPES, checksum, features
from tools.common import ROOT, WORK, digest, git, machine, read, safe
from tools.metrics import _luma, _detail, _mean

TRIALS = ("narrow", "local", "half", "groups", "reuse", "fuse")


def load_weights(path):
    buf = path.read_bytes()
    if (
        digest(path) != read(path.with_suffix(".json"))["sha256"]
        or len(buf) != 16 + 316 * 4
        or struct.unpack("<4I", buf[:16]) != (0x314D4E4C, 1, 316, checksum(buf[16:]))
    ):
        raise ValueError("Unexpected A1 payload")
    flat = torch.from_numpy(np.frombuffer(buf[16:], dtype="<f4").copy())
    blocks = flat.split([int(np.prod(shape)) for shape in SHAPES.values()])
    return [x.reshape(shape) for x, shape in zip(blocks[:-1], list(SHAPES.values())[:-1])]


def local_features(x):
    p = F.pad(x, (1, 1, 1, 1), "replicate")
    high = x - 0.25 * (p[..., 2:, 1:-1] + p[..., :-2, 1:-1] + p[..., 1:-1, 2:] + p[..., 1:-1, :-2])
    return torch.cat([x, high], 1)


def truncate(weight):
    importance = weight.abs().sum((0, 2, 3))
    return torch.argsort(importance, descending=True, stable=True)[:8].sort().values


def variant(weights, name):
    a, ab, b, bb, c, cb = weights
    if name == "narrow":
        i, j = truncate(b), truncate(c)
        a, ab, b, bb, c = a[i], ab[i], b[j][:, i], bb[j], c[:, j]
    if name == "groups":
        b = torch.cat((b[:6, :6], b[6:, 6:]))
    if name == "local":
        a = a[:, :6].contiguous()
    groups = 2 if name == "groups" else 1
    reuse = name == "reuse"
    half = name == "half"
    extract = local_features if name == "local" else features
    size = 32 if half else 64

    def forward(x, mask):
        z = F.avg_pool2d(x, 2) if half else x
        z = F.relu(F.conv2d(extract(z), a, ab), inplace=reuse)
        z = F.relu(F.conv2d(z, b, bb, groups=groups), inplace=reuse)
        z = F.conv2d(z, c, cb)
        if half:
            z = F.interpolate(z, scale_factor=2, mode="bilinear", align_corners=False)
        y = torch.addcmul(x, mask, z) if name == "fuse" else x + mask * z
        return y.clamp(0, 1)

    return forward, dict(network=[size, size], mac=sum(w.numel() for w in (a, b, c)) * size**2)


def dataset():
    base = WORK / "full/dev"
    rows = read(base / "manifest.json")["scenes"]
    if len(rows) != 8:
        raise ValueError("Full development set required")
    frames, targets = [], {}
    for row, spec in zip(rows, recipes("dev", False)):
        name = spec["asset"]
        path = base / (name + ".npz")
        if any(row[k] != v for k, v in spec.items()) or digest(path) != row["sha256"]:
            raise ValueError("Unexpected split")
        with np.load(path) as d:
            x = torch.from_numpy(d["x"]).permute(0, 3, 1, 2).contiguous()
            mask = torch.from_numpy(1.0 - d["hud"])[:, None]
            frames.extend(zip(x.split(1), mask.split(1)))
            targets[name] = d["t"], (d["hud"] < 0.5)
    return frames, targets


def timed(fn, frames):
    elapsed = []
    for x, mask in frames:
        start = time.perf_counter_ns()
        fn(x, mask)
        elapsed.append(time.perf_counter_ns() - start)
    return elapsed


def quality(fn, frames, targets, ref=None):
    rgb = torch.cat([fn(x, mask) for x, mask in frames]).permute(0, 2, 3, 1).numpy()
    if not np.isfinite(rgb).all():
        raise ArithmeticError("Non-finite output")
    scenes = {}
    for (name, (t, valid)), y in zip(targets.items(), np.split(rgb, len(targets))):
        a, b = (_detail(_luma(img))["texture"] for img in (y, t))
        scenes[name] = dict(
            mae=_mean(np.abs(y - t)[valid]), texture=_mean(np.abs(a - b)[valid]), pixels=int(valid.sum())
        )
    row = {k: float(np.mean([v[k] for v in scenes.values()])) for k in ("mae", "texture")}
    row.update(scenes=scenes)
    if ref is not None:
        row["vs_A1"] = dict(zip(("p99", "max"), np.percentile(np.abs(rgb - ref), [99, 100]).tolist()))
    return row, rgb


@torch.inference_mode()
def experiment(meta):
    frames, targets = dataset()
    weights = load_weights(ROOT / "model/A1.lnm")
    baseline, info = variant(weights, "A1")
    base_quality, ref = quality(baseline, frames, targets)
    meta["A1"] = dict(**info, **base_quality)
    limits = read(ROOT / "configs/thresholds.json")["fp32"]
    for name in TRIALS:
        test, shape = variant(weights, name)
        quality_row, _ = quality(test, frames, targets, ref)
        row = meta["tests"][name] = dict(**quality_row, **shape, ns=[])
        if name in ("reuse", "fuse") and any(row["vs_A1"][k] > v for k, v in limits.items()):
            raise ArithmeticError(f"{name}: {row['vs_A1']}")
        fn = {"A": baseline, "B": test}
        row["warmup_ns"] = {k: sum(timed(op, frames[: meta["warmup"]])) for k, op in fn.items()}
        for pair in meta["order"]:
            row["ns"].append({k: timed(fn[k], frames) for k in pair})
        for key in fn:
            values = np.concatenate([r[key] for r in row["ns"]]) / 1e6
            row[key + "_ms"] = dict(
                zip(("p50", "p95", "p99", "max"), np.percentile(values, [50, 95, 99, 100]).tolist())
            )
        row["paired_p50_delta_ms"] = [
            (float(np.median(r["B"])) - float(np.median(r["A"]))) / 1e6 for r in row["ns"]
        ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    output = parser.parse_args().out
    torch.set_num_threads(1)
    torch.manual_seed(391)
    rid = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-cost-" + uuid.uuid4().hex[:8]
    out = safe(output if output else WORK / "runs" / rid / "cost.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise FileExistsError(out)
    code = Path(__file__).resolve()
    meta = dict(
        id=rid,
        commit=git("rev-parse", "HEAD"),
        changes=git("status", "--porcelain", "-uall", "."),
        model=digest(ROOT / "model/A1.lnm"),
        source=digest(code),
        seed=391,
        protocol=digest(code.parents[1] / "docs/maliyet.md"),
        data="ortho-1/dev",
        manifest=digest(WORK / "full/dev/manifest.json"),
        machine=machine(),
        torch=torch.__version__,
        threads=torch.get_num_threads(),
        shape=[160, 64, 64, 3],
        order=["AB", "BA", "AB"],
        warmup=120,
        tests={},
        decision="diagnostic only",
        error=None,
        state="incomplete",
    )
    start = time.perf_counter()
    try:
        experiment(meta)
        meta["state"] = "complete"
    except BaseException as exc:
        meta.update(state="failed", error=str(exc))
        raise
    finally:
        meta["seconds"] = time.perf_counter() - start
        with out.open("x", encoding="utf-8") as handle:
            json.dump(meta, handle, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            handle.write("\n")
        print(out)


if __name__ == "__main__":
    main()
