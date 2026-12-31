"""Controlled training runs. A short reference with no drops anchors each ablation."""

from tools.common import ROOT, WORK, run, read
from model.fit import fit


def study(parent, short=False):
    for stage in ("A2", "A4") if not short else ("A1", "A2"):
        preset = "full" if stage == "A1" else "temporal"
        cfg = read(ROOT / f"configs/{preset}.json")
        drops = ["full"]
        if short:
            cfg["steps"] = 160
            drops += (
                ["luma", "color", "gradient", "structure", "overshoot"]
                if stage == "A1"
                else ["temporal", "reveal"]
            )
        for drop in drops:
            setting = dict(cfg, loss=drop)
            with run(stage + ("-short-" if short else "-main-") + drop, setting) as (out, m):
                m["fit"] = fit(WORK / "full", out, setting, stage, parent)
                print(m["fit"]["validation"], flush=True)
