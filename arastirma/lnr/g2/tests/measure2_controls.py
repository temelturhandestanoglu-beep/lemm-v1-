"""Run from g2 with PYTHONPATH=tests:.. and ray2 dev directory as first argument."""
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

from measure2 import reference_inventory, score
from test_measure2 import case
from tools.metrics import score as legacy

d = case()
d.update(age=np.broadcast_to(np.maximum(0, np.arange(14)-8)[:,None,None], (14,8,16)), bt=d["t0"],
         skin=np.zeros_like(d["hud"]))
y = d["t"].copy()
y[11] += .07
r = score(d, y, d["t0"])
out = {"run":"G2-043-v2","reveal":10, "first_bad":12, "last_good":11,
       "injected":.07,"legacy_jump23":legacy(d,y,d["t0"])["jump23"],
       "surface_jump23": r["surface_jump23"],"surface_jump23_n":r["surface_jump23_n"],
       "surface_jump23_coverage":r["surface_jump23_coverage"]}
y[2] += .11
r = score(d, y, d["t0"])
out.update(unrelated_injected=.11, sequence_new=r["sequence_jump23"], surface_new=r["surface_jump23"])
d["t"][11] += .07
out["legitimate_change"] = score(d, y, d["t0"])["surface_jump23"]
out["source_sha256"] = hashlib.sha256(Path("measure2.py").read_bytes()).hexdigest()
out["noise"] = {}
out["reference"] = reference_inventory()
for p in sorted(Path(sys.argv[1]).glob("*.npz")):
    data = dict(np.load(p))
    now = time.perf_counter()
    r = score(data, data["t"], data["t0"])
    metrics = ("mae", "surface_jump23", "sequence_jump23", "ghost1", "reverse1",
               "ghost2", "reverse2", "flicker", "dark_flicker")
    out["noise"][p.stem] = {k:r[k] for k in metrics+tuple(key+"_n" for key in metrics)}
    out["noise"][p.stem]["jump_mixed_age_n"] = r["jump_mixed_age_n"]
    out["noise"][p.stem]["score_ms"] = round(1000*(time.perf_counter()-now), 3)
print(json.dumps(out, indent=2, allow_nan=False, ensure_ascii=False))
