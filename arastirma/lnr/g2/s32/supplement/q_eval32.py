"""G32 and Q32 on the same Light32 development set and synthetic P1."""
import sys,json,gzip
from pathlib import Path
import numpy as np
import torch
import parity32,shape32,spatial,fit2,learn32
import rehearsal_eval32 as ev
import identity as ids
from game.proof import codes,floats

def read(name):
    return json.loads(gzip.decompress((ids.EV/name).read_bytes()))

@torch.no_grad()
def diagnostics(folder):
    torch.set_num_threads(1)
    path=folder/"q32.g2"
    fn,sha,w=shape32.load(path)
    prof=shape32.profiles(fn)
    x=parity32.sequences()[0]
    _,cpu=parity32.evaluate(path,x,ids.read(parity32.LIMITS),False)
    result=dict(cpu=cpu,exe=ids.sha(parity32.CPU),gray=shape32.gray(fn),sha=sha,
                totals=prof["totals"],screen=prof["screen_totals"])
    ids.atomic(folder/"diagnostics.json",result)
    print(cpu["fp32"],result["gray"]["pre_error"]["peak"],prof["totals"],flush=True)

def run(root,folder,out):
    torch.set_num_threads(1)
    if not (folder/"diagnostics.json").exists():
        diagnostics(folder)
    train=ids.read(folder/"train.json")
    old=read("karma.json.gz")
    control=read("karma-p1.json.gz")["model"]["light400"]
    diag=ids.read(folder/"diagnostics.json")
    net=spatial.decode((folder/"q32.g2").read_bytes())
    if (old["sources"]["light32"]!=learn32.data_id(root) or old["weights"]["light400"]["order"]!=train["order"]
        or old["weights"]["light400"]["sha"]!=control["sha"] or train["control"]!=control["sha"]
        or train["sha"]!=diag["sha"] or train["sha"]!=fit2.digest(net)):
        raise ValueError("control or weights mismatch")
    paths=learn32.paths(root,"dev")
    result=dict(script=ids.sha(__file__),train=train,g32=control,q32=diag)
    for mode in ("srgb8","fp32"):
        prev=old["light32"][mode]
        rows={}
        for p in paths:
            d=fit2.npz(p)
            if mode=="srgb8":
                for k in ("x","x0"):
                    d[k]=floats(codes(d[k]))
            y=ev.infer(net,d["x"],mode)
            y0=ev.infer(net,d["x0"],mode)
            row=ev.measure2.score(d,y,y0)
            rows[p.stem]=dict(values={k:row[k] for k in ev.METRICS},
                    support={k:ev.support(row,k) for k in ev.METRICS},
                    effect=float(abs(y-d["x"])[~d["hud"]].mean(dtype=float)))
        report={}
        for k in ev.METRICS:
            a={s:r["values"][k] for s,r in rows.items() if r["support"][k]>=64 and r["values"][k] is not None}
            b=prev["family"]["light400"][k]
            report[k]=dict(q32=float(np.mean(list(a.values()))) if a else None,
                g32=float(np.mean(list(b.values()))) if b else None,
                **ev.paired(a,{s+"-0":v for s,v in b.items()},prev["noise"]))
        result[mode]=dict(rows=rows,report=report,effect=float(np.mean([z["effect"] for z in rows.values()])))
        print(mode,report["mae"],result[mode]["effect"],flush=True)
    with out.open("xb") as f:
        f.write(gzip.compress(ids.encode(result),mtime=0))

if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
