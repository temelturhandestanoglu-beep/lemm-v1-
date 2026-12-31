"""Optional G2-F specialization. Only training and development ray2 scenes are read."""
import gzip
import hashlib
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time

import numpy as np

from prepare import sha


PRE = "5fdda3e82ef5939a732abbb37289246fae276b6f945bad978558f3829ee895c7"
MODEL = "40bc2bbcfb988dd12b98b6fe6f70606e9e9dd7f938b66237513aeed417ec4d26"
BASE = Path(__file__).resolve().parent


def read_player(exe, model, x, layers, vk):
    n, h, w = x.shape[:3]
    cmd = [exe, model, str(w), str(h)]
    if layers:
        cmd.append("layers")
    if vk:
        cmd.extend(["fp32", "stripe=64", "fuse"])
    run = subprocess.run(cmd, input=x.tobytes(), capture_output=True, check=True, timeout=240)
    if vk:
        check(json.loads(run.stderr), model, n, False)
    v = np.frombuffer(run.stdout, "<f4").reshape(n, h*w*(33 if layers else 3))
    if not np.isfinite(v).all():
        raise ArithmeticError("Nonfinite output")
    breaks = [24*h*w, 27*h*w, 30*h*w] if layers else []
    return tuple(t.reshape(n, h, w, -1) for t in np.split(v, breaks, axis=1))


def check(info, model, n, bench):
    if not (info["type"] == "CPU" and info["version"] == 3 and info["fused"]
            and info["model_id"] == int.from_bytes(model.read_bytes()[16:20],"little")
            and len(info["frames"]) == n and info["precision"] == "fp32"
            and info["bench"] == bench and not info["live_alloc_bytes"]):
        raise ArithmeticError("Device or model mismatch")


def features(a, b, limits):
    stats = {}
    for name, left, right in zip(["hidden", "gate", "delta", "y"], a, b, strict=True):
        e = np.abs(left - right)
        p99, high = float(np.quantile(e, .99)), float(e.max())
        stats[name] = dict(p99=p99, maximum=high, count=int(e.size),
                           passed=p99 <= limits["p99"] and high <= limits["max"])
    return stats


def score(measure, data, y):
    y, twin = np.split(y, 2)
    full = measure.score(data, y, twin)
    names = ["mae", "texture", "surface_jump23", "ghost1", "reverse1"]
    result = {k: full[k] for name in names for k in (name, name+"_n")}
    neighbors = measure._neighbors(measure._luma(data["x"]))
    contrast = np.maximum.reduce(neighbors)-np.minimum.reduce(neighbors)
    edge = (~data["hud"]) & (contrast >= .1)
    shift = measure._luma(y-data["t"])[edge]
    result.update(edge_n=int(edge.sum()), edge_bright=measure._mean(np.maximum(shift, 0)),
                  edge_dark=measure._mean(np.maximum(-shift, 0)))
    return result


def validate(players, model, x, limits, measure, data=None):
    parts = {k: read_player(exe, model, x, True, k != "cpu") for k, exe in players.items()}
    normal = {k: read_player(players[k], model, x, False, True)[0] for k in ("A","B")}
    against_cpu = {k: features(parts["cpu"], parts[k], limits) for k in ("A","B")}
    layers_equal = all(a.tobytes() == b.tobytes() for a,b in zip(parts["A"], parts["B"], strict=True))
    outputs_equal = all(normal[k].tobytes() == parts[k][-1].tobytes() for k in normal)
    result = dict(shape=list(x.shape), digest=hashlib.sha256(x.tobytes()).hexdigest(),
                  cpu=against_cpu, diagnostic_identical=layers_equal, normal_identical=outputs_equal,
                  y_digest={k: hashlib.sha256(y.tobytes()).hexdigest() for k, y in normal.items()})
    passed = all(v["passed"] for row in against_cpu.values() for v in row.values())
    if data is not None:
        stats = {k: score(measure, data, y) for k, y in normal.items()}
        result["scores"] = stats
        passed &= stats["A"] == stats["B"]
    result["passed"] = passed and layers_equal and outputs_equal
    return result


def edge_cases():
    v, u = np.indices((133, 37), dtype="<f4")
    distance = (u-18)*.71+(v-66)*.42
    signal = np.where(distance > 0, .86, .08)
    x = np.stack((signal, 1-signal, .12+.03*((u+v)%2)), axis=-1).astype("<f4")
    values = np.stack((x, 1-x, x*.04, x[:,::-1], x[::-1], x))
    values[:, 0, 0] = [1,0,0]
    values[:, -1, -1] = [0,0,1]
    values[:, 63, 0] = [0,1,0]
    return values


def timing(exe, model, w, h, out):
    cmd = [exe, model, str(w), str(h), "bench", "fp32", "stripe=64", "fuse"]
    rng = np.random.default_rng(2027)
    digest = hashlib.sha256()
    with out.open("xb") as f, subprocess.Popen(cmd, stdin=subprocess.PIPE,
                                                stderr=f, stdout=subprocess.PIPE) as p:
        for _ in range(3):
            frame = rng.random((h,w,3),dtype="<f4").tobytes()
            digest.update(frame)
            p.stdin.write(frame)
        p.stdin.close()
        if p.wait(timeout=240) or p.stdout.read():
            raise RuntimeError("Timing process failed")
    info = json.loads(out.read_bytes())
    check(info, model, 3, True)
    info["input"] = digest.hexdigest()
    return info


def run(root, data, work, out):
    start = time.monotonic()
    if sha(BASE/"ON-KAYIT.md") != PRE or os.environ.get("LP_NUM_THREADS") != "1":
        raise ValueError("Preregistration or thread limit mismatch")
    sys.path.insert(0, str(root))
    import scene2
    import measure2
    expected = json.loads((work/"build.json").read_bytes())
    players = {k: work/k/"build/runtime/vk/g2vk" for k in ["A", "B"]}
    players["cpu"] = work/"A/build/g2cpu"
    model = root/"models/fast.g2"
    if (sha(model) != MODEL or sha(players["cpu"]) != expected["A"]["cpu"]
            or any(sha(players[k]) != expected[k]["exe"] for k in ("A","B"))):
        raise ValueError("Identity mismatch")
    out.mkdir(parents=True)
    config = root/"configs/thresholds.json"
    limits = json.loads(config.read_bytes())["fp32"]
    log = dict(prereg=PRE, model=MODEL, build=expected, utc=time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()),
               sources={p.name:sha(p) for p in [BASE/"prepare.py", Path(__file__),
                                                root/"scene2.py", root/"measure2.py", config]},
               synthetic=True, load="concurrent, software only", threads=1,
               warmup=1, measured=2, seed=2027, limits=limits, cases=[], pairs=[])
    with (out/"checks.jsonl").open("x") as journal:
        case = dict(id="odd-edges", **validate(players, model, edge_cases(), limits, measure2))
        log["cases"].append(case)
        print(json.dumps(case, allow_nan=False), file=journal, flush=True)
        for split in ("train","dev"):
            for index, path in enumerate(scene2.verify(split, data/split)):
                with np.load(path, allow_pickle=False) as pack:
                    d = {k:pack[k] for k in pack.files}
                scene2.registration(d)
                x = np.concatenate([d["x"], d["x0"]])
                case = dict(id=split+"-"+str(index), source=sha(path),
                            **validate(players, model, x, limits, measure2, d))
                log["cases"].append(case)
                print(json.dumps(case, allow_nan=False), file=journal, flush=True)
                print(case["id"], case["passed"], flush=True)
    log["parity"] = all(r["passed"] for r in log["cases"])
    short = {}
    for w,h in [(1920,1080), (2560,1440)]:
        reference = None
        ratios = []
        for index, order in enumerate(["AB","BA","AB"]):
            sample = {}
            for k in order:
                info = timing(players[k], model, w,h, out/f"{w}-{index}-{k}.json")
                if reference is None:
                    reference = info["input"]
                if info["input"] != reference or info["stripe"] != 64:
                    raise ValueError("Different input or strip")
                sample[k] = info
            times = {m:{k:median(r[m] for r in v["frames"][1:]) for k,v in sample.items()}
                     for m in ("total_ms","model_ms")}
            saving = 1-times["total_ms"]["B"]/times["total_ms"]["A"]
            ratios.append(saving)
            log["pairs"].append(dict(order=order, sample=sample, median=times, saving=saving))
            print(w,order,times["total_ms"],saving, flush=True)
        short[w] = dict(saving=ratios, median=median(ratios),
                        passed=min(ratios)>0 and median(ratios)>=.05)
    log.update(summary=short, elapsed=time.monotonic()-start)
    log["passed"] = log["parity"] and all(v["passed"] for v in short.values())
    body = json.dumps(log, allow_nan=False, separators=(",",":")).encode()
    with (out/"spec.json.gz").open("xb") as f:
        f.write(gzip.compress(body, mtime=0))


if __name__ == "__main__":
    run(*(Path(arg).resolve() for arg in sys.argv[1:]))
