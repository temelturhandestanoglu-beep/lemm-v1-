"""Post-hoc, synthetic P1 and mean absolute effect. Development only."""
import argparse
import gzip
from pathlib import Path
import numpy as np
import torch
import identity as ids
import learn32
import rehearsal_eval32
import scene2
import shape32
from game.proof import codes,floats


def effects(net,paths):
    rows={}
    for p in paths:
        with np.load(p,allow_pickle=False) as d:
            x,mask=d["x"],~d["hud"]
        row=dict(n=int(mask.sum()))
        for mode in ("fp32","srgb8"):
            v=x if mode=="fp32" else floats(codes(x))
            y=rehearsal_eval32.infer(net,v,mode)
            row[mode]=float(abs(y-v)[mask].mean(dtype=float))
        rows[p.stem]=row
    return dict(rows=rows,**{k:float(np.mean([r[k] for r in rows.values()])) for k in ("fp32","srgb8")})


def run(light,ray,out):
    torch.set_num_threads(1)
    nets,src,weights=rehearsal_eval32.load_models(light,ray,out)
    datasets=dict(light32=learn32.paths(light,"dev"),ray2=scene2.verify("dev",ray/"dev"))
    result={}
    for k,steps in (("light",400),("mix",1200)):
        name=k+str(steps)
        path=out/k/"g32-391"/f"step{steps}.g2"
        fn,sha,w=shape32.load(path)
        if w!=32 or sha!=weights[name]["sha"]:
            raise ValueError("weights changed")
        gray=shape32.gray(fn)
        p1=shape32.profiles(fn)
        effect={key:effects(nets[name],paths) for key,paths in datasets.items()}
        result[name]=dict(sha=sha,gray=gray,totals=p1["totals"],screen=p1["screen_totals"],effect=effect)
        print(name,gray["pre_error"]["peak"],p1["totals"],[a["fp32"] for a in effect.values()],flush=True)
    return dict(development_only=True,post_hoc=True,model=result,sources=src,script=ids.sha(__file__),
                evaluator=ids.sha(rehearsal_eval32.__file__),shape=ids.sha(shape32.__file__),
                profile=ids.sha(shape32.profile2.__file__))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for k in ("light","ray","out","evidence"):
        ap.add_argument(k,type=Path)
    args=ap.parse_args()
    if args.evidence.exists():
        raise FileExistsError(args.evidence)
    result=run(args.light,args.ray,args.out)
    with args.evidence.open("xb") as f:
        f.write(gzip.compress(ids.encode(result),mtime=0))
