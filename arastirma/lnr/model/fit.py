import os
import random
import time

import numpy as np
import torch
import torch.nn.functional as F

from data.scenes import verify
from model.net import Net, export
from tools.common import digest, save, safe

WEIGHTS = {
    "pixel": 1.0,
    "luma": 0.25,
    "color": 0.2,
    "structure": 0.12,
    "gradient": 0.15,
    "overshoot": 0.08,
    "temporal": 0.2,
    "reveal": 0.2,
}
KEYS = ("x", "t", "mv", "depth", "hud", "age", "valid", "cut")


def load_data(folder):
    scenes = []
    for path in sorted(folder.glob("*.npz")):
        with np.load(path) as d:
            scenes.append({k: torch.from_numpy(d[k]) for k in KEYS})
    return {k: torch.stack([s[k] for s in scenes]) for k in KEYS}


def sample(data, batch, size, steps, single):
    n, f, h, w, _ = data["x"].shape
    rows = []
    for _ in range(batch):
        s, k, i, j = (
            (0, 0, 0, 0)
            if single
            else (
                random.randrange(n),
                random.randrange(f - steps + 1),
                4 * random.randrange((h - size) // 4 + 1),
                4 * random.randrange((w - size) // 4 + 1),
            )
        )
        rows.append((s, slice(k, k + steps), slice(i, i + size), slice(j, j + size)))
    out = {}
    for key, a in data.items():
        v = torch.stack([a[r[: a.ndim]] for r in rows])
        if key != "cut":
            v = v.unsqueeze(-1) if v.ndim == 4 else v
            v = v.permute(1, 0, 4, 2, 3).contiguous()
        else:
            v = v.T
        out[key] = v
    return out


def objective(net, d, stage, drop):
    parts = {k: [] for k in WEIGHTS}
    count = dict.fromkeys(parts, 0)

    def term(k, v, mask=None):
        if mask is not None:
            v = v.masked_select(mask)
        if v.numel():
            parts[k].append(v.mean())
            count[k] += v.numel()

    prev = error = None
    # A4 changes only the supplied guidance, never the independent loss mask or warp.
    variant = random.randrange(4) if stage in ("A2", "A4") else 0
    if stage != "A4":
        variant = 0
    for i, x in enumerate(d["x"]):
        t, mv, z, hud, age, valid = (d[k][i] for k in KEYS[1:-1])
        if prev is not None and d["cut"][i].any():
            prev = prev.masked_fill(d["cut"][i, :, None, None, None].bool(), 100.0)
        flow = (mv, mv * 0, -mv * 0.5, mv)[variant]
        y, prev, _ = net.frame(x, flow, z, hud, prev, 2, variant != 1, variant == 0)
        err = y - t
        l = (err * err.new_tensor([0.2126, 0.7152, 0.0722])[None, :, None, None]).sum(1, keepdim=True)
        term("pixel", (err.square() + 1e-6).sqrt() - 0.001)
        term("luma", l.abs())
        term("color", (err - l).abs())
        term("structure", F.avg_pool2d(err, 4).abs())
        for axis in (-1, -2):
            term("gradient", torch.diff(err, dim=axis).abs())
        high = F.max_pool2d(t, 3, 1, 1)
        low = -F.max_pool2d(-t, 3, 1, 1)
        term("overshoot", F.relu(y - high) + F.relu(low - y), (high - low > 0.03))
        term("reveal", err.abs(), (age >= 1) & (age <= 2))
        if error is not None:
            h, w = err.shape[-2:]
            gy, gx = torch.meshgrid(torch.arange(h), torch.arange(w), indexing="ij")
            a, b = gx + mv[:, 0], gy + mv[:, 1]
            grid = torch.stack([(a + 0.5) * 2 / w - 1, (b + 0.5) * 2 / h - 1], -1)
            ok = ((a >= 0) & (a <= w - 1) & (b >= 0) & (b <= h - 1))[:, None] & valid.bool()
            term("temporal", (err - F.grid_sample(error, grid, align_corners=False)).abs(), ok)
        error = err
    terms = {k: sum(v) / len(v) * WEIGHTS[k] for k, v in parts.items() if v and k != drop}
    return sum(terms.values()), {k: float(v.detach()) for k, v in terms.items()}, count


@torch.no_grad()
def validate(net, val, temporal):
    # Fixed prefix across all validation scenes. Evaluation of complete scenes is separate.
    prev = None
    errors = []
    for i in range(4):
        x, t, mv, z, hud = (val[k][:, i] for k in KEYS[:5])
        y, prev, _ = net.frame(
            x.permute(0, 3, 1, 2),
            mv.permute(0, 3, 1, 2),
            z[:, None],
            hud[:, None],
            prev,
            2 if temporal else 0,
        )
        errors.append((y.permute(0, 2, 3, 1).clamp(0, 1) - t).abs().mean())
    return float(torch.stack(errors).mean())


def fit(root, out, cfg, stage="A1", parent=None, resume=None, stop=None):
    if stage not in ("single", "A1", "A2", "A4"):
        raise ValueError(stage)
    safe(out).mkdir(exist_ok=True)
    verify(root)
    data = {k: digest(root / k / "manifest.json") for k in ("train", "dev")}
    train, val = load_data(root / "train"), load_data(root / "dev")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    random.seed(cfg["seed"])
    torch.manual_seed(cfg["seed"])
    net = Net()
    temporal = stage in ("A2", "A4")
    if temporal:
        parent_state = torch.load(safe(parent), weights_only=True)
        if parent_state["stage"] != "A1" or parent_state["data"] != data:
            raise ValueError("expected matched A1")
        net.load_state_dict(parent_state["best"])
    first = export(net, out / "initial.lnm")
    opt = torch.optim.Adam(net.parameters(), lr=cfg["lr"])
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt, cfg["steps"], eta_min=0.00015)
    best, at, start, stall, curve, weights = float("inf"), 0, 0, 0, [], None
    if resume:
        s = torch.load(safe(resume), weights_only=True)
        if (s["cfg"], s["stage"], s["data"], s["first"]) != (cfg, stage, data, first):
            raise ValueError("resume provenance")
        net.load_state_dict(s["net"])
        opt.load_state_dict(s["opt"])
        schedule.load_state_dict(s["schedule"])
        torch.set_rng_state(s["rng"])
        random.setstate(s["order"])
        best, at, start, stall, curve, weights = (
            s[k] for k in ("value", "at", "step", "stall", "curve", "best")
        )
    tic = time.perf_counter()
    for step in range(start + 1, cfg["steps"] + 1):
        d = sample(train, cfg["batch"], cfg["crop"], 3 if temporal else 1, stage == "single")
        loss, terms, count = objective(net, d, stage, cfg["loss"])
        opt.zero_grad()
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0, error_if_nonfinite=True)
        opt.step()
        schedule.step()
        row = dict(
            step=step,
            loss=loss.item(),
            terms=terms,
            count=count,
            grad=float(norm),
            next_lr=schedule.get_last_lr()[0],
        )
        curve.append(row)
        if step % cfg["check"] == 0 or step == cfg["steps"]:
            score = loss.item() if stage == "single" else validate(net, val, temporal)
            row["validation"] = score
            stall += 1
            if score < best - 1e-6:
                best, at, stall = score, step, 0
                weights = {k: v.clone() for k, v in net.state_dict().items()}
        if step % cfg["check"] == 0 or step in (cfg["steps"], stop):
            state = dict(
                stage=stage,
                cfg=cfg,
                data=data,
                net=net.state_dict(),
                opt=opt.state_dict(),
                schedule=schedule.state_dict(),
                first=first,
                rng=torch.get_rng_state(),
                order=random.getstate(),
                best=weights,
                step=step,
                at=at,
                value=best,
                stall=stall,
                curve=curve,
            )
            torch.save(state, out / "pending.pt")
            os.replace(out / "pending.pt", out / "last.pt")
            if step == stop or stall >= cfg["patience"]:
                break
    result = dict(
        stage=stage,
        config=cfg,
        initial=first,
        seconds=time.perf_counter() - tic,
        data=data,
        parameters=sum(p.numel() for p in net.parameters()),
        optimizer="Adam cosine",
        weights=WEIGHTS,
        steps=step,
        best_step=at,
        start_loss=curve[0]["loss"],
        end_loss=curve[-1]["loss"],
        stopped=stall >= cfg["patience"],
        interrupted=step == stop,
        curve=curve,
    )
    if os.name == "posix":
        import resource

        result["process_maxrss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if not result["interrupted"]:
        result["last"] = export(net, out / "last.lnm")
        net.load_state_dict(weights)
        result.update(
            best=export(net, out / "best.lnm"), validation=best, blend=net.logit.sigmoid().item()
        )
    save(out / "learning.json", result)
    return {k: v for k, v in result.items() if k != "curve"}
