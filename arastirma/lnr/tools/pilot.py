import numpy as np

from data.scenes import generate, verify
from model.fit import fit
from tools.common import WORK, ROOT, build, read, save, run
from tools.metrics import controls, score, visuals
from tools.play import replay, check_export


from tools.evaluate import classic


def pilot():
    cfg = read(ROOT / "configs/pilot.json")
    with run("pilot", cfg) as (out, m):
        root = WORK / "small"
        m["controls"] = controls()
        generate(root, "train", True)
        dev = generate(root, "dev", True)
        verify(root)
        m["single"] = fit(root, out / "single", cfg, "single")
        m["fit"] = fit(root, out / "train", cfg)
        build()
        model = out / "train/best.lnm"
        m["equivalence"] = check_export(out, out / "train/last.pt", model, dict(np.load(dev[0])))
        m["metrics"] = {}
        for path in dev:
            d = dict(np.load(path))
            y = replay(out, model, d, 0, keep=True)
            by = replay(out, model, d, 0, twin=True)
            random = out / "train/initial.lnm"
            variants = {
                "raw": (d["x"], d["bx"]),
                "classic": (classic(d["x"]), classic(d["bx"])),
                "random": (replay(out, random, d, 0), replay(out, random, d, 0, twin=True)),
                "A1": (y, by),
            }
            rows = {k: score(d, *v) for k, v in variants.items()}
            save(out / (path.stem + ".json"), rows)
            m["metrics"][path.stem] = {k: v["mae"] for k, v in rows.items()}
            visuals(out / path.stem, d, y)
        print(m["fit"]["best"], m["metrics"])
