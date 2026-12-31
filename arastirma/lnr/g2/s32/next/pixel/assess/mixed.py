"""Worst intersection masks in the open panels. Always distinguish under-support."""
import argparse
from pathlib import Path

from identity import sha
from benefit import base
from . import paired as p
from .table import check

GROUPS = ("moving_stone","dark_metal","lit_skin","plant_edge","invalid_motion","flash",
          "strong","protect","changed","unchanged")


def summary(extra,key):
    included={k:r[key] for k,r in sorted(extra.items()) if r[key]["n"]>=64}
    pairs={k:r["mae"]-r["raw"] for k,r in included.items()}
    paired=p.stats(list(pairs.values()),list(pairs))
    values={t:p.stats([r[t] for r in included.values()]) for t in
            ("mae","raw","effect","twin","chroma","texture","saturation")}
    return dict(supported=len(pairs)>=8,loss_vs_x=paired,values=values,
                omitted={k:r[key]["n"] for k,r in extra.items() if k not in included})


def collect(results,models,jobs):
    out={}
    for k in jobs:
        f=results/(k+".json.gz")
        tag=models/k/"model.lnr"
        if not tag.exists():
            tag=models/(k+".lnr")
        data=base.load(f)
        check(data,sha(tag))
        rows={}
        for name,q in data["sets"].items():
            if set(q["rows"])!=set(q["extra"]):
                raise ValueError("missing extra groups")
            rows[name]={g:summary(q["extra"],g) for g in GROUPS}
        out[k]=dict(model=data["model"],report=sha(f),sets=rows)
    return dict(regression_only=True,diagnostic=True,methods=out,
                source=sha(__file__),statistics=sha(p.__file__))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("results",type=Path)
    parser.add_argument("models",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("jobs",nargs="+")
    args=parser.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    base.save(args.out,collect(args.results,args.models,args.jobs))
