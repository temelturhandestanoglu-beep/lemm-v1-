"""Exercise the 120+1000 paired harness on a repeated dev clip. Never a game benchmark."""

import numpy as np

from tools.common import WORK, ROOT, run, read, save
from tools.play import frames, stream, binary
from tools.bench import bench, HEADER
from data.scenes import generate


def repeat_clip(clip, count):
    for i in range(count):
        header, x = clip[i % len(clip)]
        fields = list(HEADER.unpack(header))
        fields[3] = i
        fields[8] = i / 60
        yield HEADER.pack(*fields), x


if __name__ == "__main__":
    cfg = read(ROOT / "configs/hardware.json")
    with run("loop", cfg) as (p, m):
        generate(WORK / "full", "dev")
        d = dict(np.load(WORK / "full/dev/quarry-1.npz"))
        src = p / "stream.lnr"
        stream(src, repeat_clip(list(frames(d)), cfg["warmup"] + cfg["frames"]))
        m["source"] = "synthetic quarry-1 repeated 56 times"
        for vk in (False, True):
            out = p / ("vulkan" if vk else "cpu")
            out.mkdir()
            r = bench(out, binary(vk), ROOT / "model/A4.lnm", 2, vk, "fp32", True, src)
            r["source"] = m["source"]
            save(out / "benchmark.json", r)
            m["model"] = r["model_sha256"]
            m[out.name] = r["paired_p99_ms_B_minus_A"]
            print(out.name, m[out.name], flush=True)
