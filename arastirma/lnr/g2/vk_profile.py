"""Short software/hardware Vulkan spot measurements, separate from gameplay."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import uuid

import numpy as np

ROOT = Path(__file__).resolve().parent


def frames(w, h, n):
    rng = np.random.default_rng(2027)
    for _ in range(n):
        yield rng.random((h, w, 3), dtype="<f4").tobytes()


def summarize(rows):
    summary = {name: dict(zip(("p50", "p95", "p99", "max"),
                              np.percentile([r[name] for r in rows], [50, 95, 99, 100]).tolist()))
               for name in rows[0] if name.endswith("_ms")}
    spikes = [r["total_ms"] > 16.667 for r in rows]
    summary.update(spikes=sum(spikes), consecutive=sum(a and b for a, b in zip(spikes[:-1], spikes[1:])))
    return summary


def measure(model, vk, work):
    """Short one-factor conditions, equal input hashes per size. Never counts rendered FPS."""
    work = Path(work)
    if work.is_symlink() or not work.resolve().is_relative_to((ROOT/".work").resolve()):
        raise ValueError("Private profile output required")
    rid = "profile-"+time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())+"-"+uuid.uuid4().hex[:8]
    out = work/rid
    out.mkdir(parents=True)
    version = int.from_bytes(Path(model).read_bytes()[4:8], "little")
    cases = [("fp32", 64, False), ("fp16", 64, False), ("fp32", 128, False)]
    if version == 3:
        cases.append(("fp32", 64, True))
    report = dict(id=rid, model=hashlib.sha256(Path(model).read_bytes()).hexdigest(),
                  executable=hashlib.sha256(Path(vk).read_bytes()).hexdigest(),
                  seed=2027, source="synthetic", warmup=1, measured=2,
                  git=subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                                     capture_output=True).stdout.strip(),
                  load="concurrent research workloads", threads=os.getenv("LP_NUM_THREADS"),
                  status="ön inceleme", fps=None, latency=None, comparison=None, runs=[])
    start = time.monotonic()
    for w, h in [(1920, 1080), (2560, 1440)]:
        source = None
        for prec, stripe, fused in cases:
            name = f"{w}-{prec}-{stripe}"
            cmd = [vk, model, str(w), str(h), "bench", prec, f"stripe={stripe}"]
            if fused:
                name += "-fuse"
                cmd.append("fuse")
            raw = out/(name+".json")
            sha = hashlib.sha256()
            with raw.open("xb") as f, subprocess.Popen(cmd, stdin=subprocess.PIPE,
                                                        stdout=subprocess.PIPE, stderr=f) as p:
                for frame in frames(w, h, 3):
                    sha.update(frame)
                    p.stdin.write(frame)
                p.stdin.close()
                if p.wait(timeout=600) or p.stdout.read():
                    raise RuntimeError(f"Failed benchmark {name}, see {raw}")
            r = json.loads(raw.read_bytes())
            if source and source != sha.hexdigest():
                raise ValueError("Input sequences diverged")
            source = sha.hexdigest()
            if (r["precision"] != prec or r["stripe"] != stripe or not r["bench"] or
                    r["version"] != version or r["fused"] != fused or r["layers"] or r["live_alloc_bytes"] or len(r["frames"]) != 3):
                raise ValueError("Mismatched timing case")
            r["summary"] = summarize(r["frames"][1:])
            r["input"] = source
            report["runs"].append(r)
            report["seconds"] = time.monotonic()-start
            with (out/f"result-{len(report['runs'])}.json").open("x") as f:
                json.dump(report, f, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
                f.write("\n")
            print(rid, name, r["summary"]["total_ms"], r["summary"]["model_ms"], flush=True)
    return out/f"result-{len(report['runs'])}.json"
