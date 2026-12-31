"""Paired descriptive changes in the same eight open geometry families."""
import gzip
import json
import sys
from pathlib import Path

import numpy as np

from shape32 import FAMILIES,ORIGINAL


def read(path):
    blob = Path(path).read_bytes()
    return json.loads(gzip.decompress(blob) if str(path).endswith(".gz") else blob)


def compare(base,test):
    if (base["model"]!=ORIGINAL or base["script"]!=test["script"]
            or base["dependencies"]!=test["dependencies"]):
        raise ValueError("Expected frozen original and matching evaluators")
    out = dict(baseline=ORIGINAL,candidate=test["model"],scope="dev",method="original_minus_candidate")
    for precision in ("fp32","srgb8"):
        samples = {}
        for name in FAMILIES:
            a,b = [z["families"][name]["scales"] for z in (base,test)]
            row = {}
            for k in ("near","far"):
                if a[k]["sha256"]!=b[k]["sha256"]:
                    raise ValueError("Mismatched controls")
                x,y = [s[k] if precision=="fp32" else s[k]["screen"] for s in (a,b)]
                if x["edge_n"]!=y["edge_n"] or x["lines"]!=y["lines"]:
                    raise ValueError("Inconsistent reference")
                for key in ("lost","extra","vanished","doubled","position","width"):
                    if key in ("position","width"):
                        if not x[key]["n"] or not y[key]["n"]:
                            value = None
                        else:
                            value = x[key]["mean"]-y[key]["mean"]
                    else:
                        denom = x["lines"] if key in ("vanished","doubled") else x["edge_n"]
                        value = (x[key]-y[key])/denom if denom else None
                    row.setdefault(key,[]).append(value)
            samples[name] = {k:float(np.mean(v)) if None not in v else None for k,v in row.items()}
        report = {}
        for k in next(iter(samples.values())):
            deltas = {name:d[k] for name,d in samples.items() if d[k] is not None}
            vals = np.array(list(deltas.values()))
            result = dict(n=len(vals),deltas=deltas,mean=None,p95=None,worst=None,min=None,ci=None)
            if len(vals):
                draws = np.random.default_rng(2027).choice(vals,(4000,len(vals))).mean(1)
                result.update(mean=float(vals.mean()),p95=float(np.percentile(vals,95)),
                              worst=min(deltas,key=deltas.get),min=float(vals.min()),
                              ci=np.percentile(draws,[2.5,97.5]).tolist())
            report[k] = result
        out[precision] = report
    return out


if __name__=="__main__":
    print(json.dumps(compare(read(sys.argv[1]),read(sys.argv[2])),allow_nan=False,indent=2))
