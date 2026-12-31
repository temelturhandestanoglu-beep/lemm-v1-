"""Frame normalization and native player adapter. No training dependency."""

import json
import subprocess
import sys
import uuid

import numpy as np

from tools.bench import HEADER, MAGIC
from tools.common import WORK, ROOT, safe, digest, read, save


def binary(vk=False):
    folder = WORK / "vkbuild/vk" if vk else WORK / "build"
    name = "lnrvk" if vk else "lnrcpu"
    return folder / ("Release/" + name + ".exe" if sys.platform == "win32" else name)


def convert(a, fmt):
    if (
        fmt == "linear709"
        and a.dtype == np.float32
        and np.isfinite(a).all()
        and a.min() >= 0
        and a.max() <= 1
    ):
        return a
    if fmt in ("srgb8", "srgb10") and a.dtype == np.dtype("uint8" if fmt == "srgb8" else "uint16"):
        v = a.astype("f") / (255 if fmt == "srgb8" else 1023)
        if v.max() <= 1:
            return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    raise ValueError("invalid or unsupported transfer / range")


def guides(mv, z, h, w, scale=(1, 1), jitter=(0, 0), inverted=False):
    def expand(v):
        if v is None:
            return None
        a, b = v.shape[:2]
        return v[
            ((np.arange(h) + 0.5) * a / h).astype(int)[:, None],
            ((np.arange(w) + 0.5) * b / w).astype(int)[None, :],
        ]

    flow = expand(mv)
    if flow is not None:
        flow = flow * np.array(scale, "f") + np.array(jitter, "f")
    depth = expand(z)
    return flow, 1 - depth if inverted and depth is not None else depth


def frames(d, policy="full", twin=False):
    pre = "b" if twin else ""
    x = d[pre + "x"]
    if x.ndim != 4 or x.shape[-1] != 3:
        raise ValueError("RGB frames required")
    f, h, w, _ = x.shape
    if policy not in (
        "full",
        "legacy",
        "estimated",
        "noDepth",
        "noFlow",
        "wrong",
        "reset",
        "auto",
        "noHUD",
        "freeze",
        "shuffle",
    ):
        raise ValueError("unknown guide policy")
    if not (f and 0 < h <= 4096 and 0 < w <= 4096 and w * h <= 4096 * 2160):
        raise ValueError("dimensions")
    if d["cut"].shape != (f,) or not np.isin(d["cut"], [0, 1]).all():
        raise ValueError("cut flags")
    for key, shape in ((pre + "mv", (f, h, w, 2)), (pre + "depth", (f, h, w)), ("hud", (f, h, w))):
        if key in d and (d[key].shape != shape or not np.isfinite(d[key]).all()):
            raise ValueError("guide layout " + key)
    for i, rgb in enumerate(x):
        a = np.zeros((h, w, 7), "<f4")
        a[..., :3] = convert(rgb, "linear709")
        flags = int(bool(d["cut"][i]) or policy == "reset")
        if policy not in ("legacy", "noFlow", "freeze", "auto") and pre + "mv" in d:
            flags |= 2
            m = d[pre + "mv"][i]
            if policy == "estimated":
                # Block estimates, occasional one-frame lag and dropout.
                m = d[pre + "mv"][max(0, i - int(i % 4 == 0))]
                m = guides(m[::4, ::4], None, h, w)[0]
                m = np.round(m * 2) / 2 if i % 5 else 0
            elif policy == "shuffle":
                grid = np.indices((h, w))[::-1].transpose(1, 2, 0).astype("f")
                m = (
                    np.random.default_rng(390 + i).permutation(grid.reshape(-1, 2)).reshape(h, w, 2)
                    - grid
                )
            elif policy == "wrong":
                m = -2 * m
            a[..., 3:5] = m
        if policy not in ("legacy", "estimated", "noDepth", "freeze", "auto") and pre + "depth" in d:
            flags |= 4
            a[..., 5] = d[pre + "depth"][i]
        if policy not in ("legacy", "estimated", "noHUD", "auto") and "hud" in d:
            flags |= 8
            a[..., 6] = d["hud"][i]
        if policy == "auto":
            flags |= 8
            a[..., 6] = (rgb.min(-1) > 0.93) & (rgb.max(-1) - rgb.min(-1) < 0.005)
        yield HEADER.pack(MAGIC, w, h, i, 1, flags, 0, 0, i / 60, 1.0, 0, 0), a


def stream(path, items):
    with safe(path).open("xb") as f:
        for head, payload in items:
            f.write(head)
            f.write(payload.tobytes())


def execute(model, src, dst, mode, debug=0, vk=False, precision="fp32", repeat=1):
    args = [binary(vk), model, src, safe(dst), str(mode), str(debug), precision, str(repeat)]
    p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(
            p.stderr.strip() + " after " + str(p.stdout.count('"id"')) + " completed records"
        )
    return json.loads(p.stdout)


def replay(
    out, model, d, mode, policy="full", twin=False, debug=False, vk=False, precision="fp32", keep=False
):
    name = uuid.uuid4().hex[:12]
    src = out / (name + ".lnr")
    dst = out / (name + ".rgb")
    stream(src, frames(d, policy, twin))
    stats = execute(model, src, dst, mode, int(debug), vk, precision)
    f, h, w, _ = d["x"].shape
    y = np.fromfile(dst, "<f4").reshape(f, 5 if debug else 1, h, w, 3)
    if len(stats["frames"]) != f or not np.isfinite(y).all():
        raise ValueError("bad output")
    if keep:
        save(
            out / (name + ".json"),
            dict(
                model=digest(model),
                raw=src.name,
                output=dst.name,
                stats=stats,
                layout=["Y", "delta", "aligned", "confidence", "blend"] if debug else ["Y"],
            ),
        )
    else:
        # Only the two transient pipes just created by this invocation.
        src.unlink()
        dst.unlink()
    return y if debug else y[:, 0]


def reference(net, d, mode, policy="full"):
    import torch

    prev = None
    result = []
    with torch.no_grad():
        for head, a in frames(d, policy):
            flags = HEADER.unpack(head)[5]
            if flags & 1:
                prev = None
            x, mv, z, hud = torch.from_numpy(a).permute(2, 0, 1)[None].split([3, 2, 1, 1], 1)
            _, prev, parts = net.frame(x, mv, z, hud, prev, mode, bool(flags & 2), bool(flags & 4))
            result.append(torch.cat(parts).permute(0, 2, 3, 1).numpy())
    return np.stack(result)


def difference(a, b, precision):
    if a.shape != b.shape:
        raise ValueError("inconsistent tensors")
    limit = read(ROOT / "configs/thresholds.json")[precision]
    result = {}
    for k, v in zip(["Y", "delta", "aligned", "confidence", "blend"], np.abs(a - b).swapaxes(0, 1)):
        p = float(np.percentile(v, 99))
        maximum = float(v.max())
        result[k] = dict(
            p99=p,
            max=maximum,
            last=float(v[-1].max()),
            worst_frame=int(np.unravel_index(v.argmax(), v.shape)[0]),
            passed=p <= limit["p99"] and maximum <= limit["max"],
        )
    return result


def check_export(out, checkpoint, model, d, mode=0):
    import torch
    from model.net import Net, export

    state = torch.load(safe(checkpoint), weights_only=True)
    net = Net()
    net.load_state_dict(state["best"])
    if export(net, out / "verified.lnm") != digest(model):
        raise ValueError("different serialized model")
    actual = replay(out, model, d, mode, debug=True, keep=True)
    result = difference(reference(net, d, mode), actual, "fp32")
    save(out / "equivalence.json", result)
    if not all(v["passed"] for v in result.values()):
        raise ArithmeticError(result)
    return result
