"""Independent G2-S tensor checks. Output rows are numerical tests, not quality scores."""
import hashlib
import json
import subprocess
import time
import uuid
from pathlib import Path

import numpy as np
import torch
import spatial


SEED = 2027
NAMES = ("first", "second", "delta", "y")
ROOT = Path(__file__).resolve().parent


def probes():
    random = np.random.default_rng(SEED)
    for n, h, w in [(2, 1, 1), (4, 128, 32), (127, 17, 23), (5, 137, 35)]:
        x = random.random((n, h, w, 3), dtype=np.float32)
        x[:, :h//3] *= .04
        x[:, :, 0] = 1
        x[0] = 0
        x[-1] = x[0]
        if n == 2:
            x[1] = 1
        for frame in range(1, n-1):
            x[frame, :, frame % w] = (.95, .1, 0.)
        yield x


def run(exe, model, x, *options):
    _, h, w, _ = x.shape
    result = subprocess.run([exe, model, str(w), str(h), *options], input=x.tobytes(),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[-600:])
    return result.stdout, json.loads(result.stderr or b'{}')


def unpack(buf, x, channels):
    n, h, w = x.shape[:3]
    f = np.frombuffer(buf, "<f4").reshape(n, (2*channels+6)*h*w)
    if not np.isfinite(f).all():
        raise ValueError("Non-finite response")
    return tuple(v.reshape(n, h, w, -1) for v in
                 np.split(f, np.array([channels, 2*channels, 2*channels+3])*h*w, axis=1))


def errors(a, b, limits):
    result = {}
    for name, lhs, rhs in zip(NAMES, a, b, strict=True):
        if lhs.shape != rhs.shape:
            raise ValueError("Mismatched shapes")
        e = np.abs(lhs-rhs)
        p99, maximum = float(np.quantile(e, .99)), float(e.max())
        worst = np.unravel_index(e.argmax(), e.shape)
        result[name] = dict(p99=p99, max=maximum, last=float(e[-1].max()),
                            worst=[int(i) for i in worst], n=int(e.size),
                            passed=(p99 <= limits["p99"] and maximum <= limits["max"]))
    return result


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@torch.no_grad()
def verify(model, cpu, vk):
    torch.set_num_threads(1)
    config = json.loads((ROOT/"configs/thresholds.json").read_bytes())
    data = Path(model).read_bytes()
    net = spatial.decode(data)
    if spatial.encode(net) != data:
        raise ValueError("Weight re-export mismatch")
    model_id = int.from_bytes(data[16:20], "little")
    result = dict(model=Path(model).name, sha256=digest(model), model_id=model_id,
                  width=net.w, torch=torch.__version__, seed=SEED, roundtrip=True,
                  binaries=[digest(cpu), digest(vk)], passed=True, rows=[])
    for x in probes():
        a, b, delta = (z.permute(0, 2, 3, 1).numpy() for z in net.layers(spatial.tensor(x)))
        ref = (a, b, delta, (x+delta).clip(0, 1))
        row = dict(shape=list(x.shape), input_sha256=hashlib.sha256(x.tobytes()).hexdigest())
        cpu_parts = unpack(run(cpu, model, x, "layers")[0], x, net.w)
        pairs = {"torch_cpu": errors(ref, cpu_parts, config["fp32"])}
        gpu = {}
        for precision in ("fp32", "fp16"):
            buf, stats = run(vk, model, x, "layers", precision)
            if (len(stats["frames"]) != len(x) or stats["model_id"] != model_id
                    or stats["precision"] != precision or stats["live_alloc_bytes"]):
                raise ValueError("Model, frame, precision or lifetime mismatch")
            result["device"] = {k: stats[k] for k in ("type", "device", "driver", "api")}
            gpu[precision] = unpack(buf, x, net.w)
            pairs["cpu_"+precision] = errors(cpu_parts, gpu[precision], config[precision])
            if len(x) > 2 and not np.array_equal(gpu[precision][3][0], gpu[precision][3][-1]):
                raise ValueError("Stateless replay drift")
        pairs["fp32_fp16"] = errors(gpu["fp32"], gpu["fp16"], config["fp16"])
        row["pairs"] = pairs
        if x.shape[1] > 64:
            alternative, _ = run(vk, model, x, "layers", "stripe=17")
            row["other_stripe_identical"] = all(np.array_equal(a, b) for a, b in
                                                  zip(gpu["fp32"], unpack(alternative, x, net.w), strict=True))
            result["passed"] &= row["other_stripe_identical"]
        result["passed"] &= all(v["passed"] for pair in pairs.values() for v in pair.values())
        result["rows"].append(row)
    return result


def execute(model, cpu, vk, work):
    """Record a unique attempt even when a check fails. Return the JSON path."""
    work = Path(work)
    if work.is_symlink() or not work.resolve().is_relative_to((ROOT/".work").resolve()):
        raise ValueError("Private check output required")
    work.mkdir(parents=True, exist_ok=True)
    rid = "vk-"+time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())+"-"+uuid.uuid4().hex[:8]
    dst = work/(rid+".json")
    start = time.monotonic()
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    paths = list((ROOT/"runtime/vk").glob("*")) + [
        ROOT/"runtime/cpu.cpp", ROOT/"runtime/model.h", ROOT/"spatial.py", Path(__file__),
        ROOT/"configs/thresholds.json"]
    result = dict(id=rid, commit=git.stdout.strip() or None, passed=False, error=None,
                  source={str(p.resolve().relative_to(ROOT)): digest(p) for p in sorted(paths) if p.is_file()})
    try:
        result.update(verify(model, cpu, vk))
    except Exception as exc:
        result["error"] = str(exc)
        raise
    finally:
        result["seconds"] = time.monotonic()-start
        with dst.open("x") as f:
            json.dump(result, f, allow_nan=False, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
        print(dst, flush=True)
    if not result["passed"]:
        raise ArithmeticError("A tensor exceeded its preregistered tolerance")
    return dst
