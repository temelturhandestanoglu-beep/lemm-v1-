"""Equal family weighting for the two development domains. No holdout path."""
import argparse
from pathlib import Path
import gzip
import numpy as np
import torch
import fit2
import identity as ids
import learn32
import light32
import measure2
import rehearsal32
import scene2
import spatial
from game.proof import codes,floats

METRICS=("mae texture chroma gradient flicker shadow black dark_flicker clip extra_clip_x "
         "surface_jump23 moving_mae static_mae new_mae contrast_mae").split()
METRICS += [f"mat{i}_{k}" for i in range(1,7) for k in ("mae","texture","flicker")]
METRICS += [k+a for a in ("1","2","3_6","7p") for k in ("ghost","reverse","background")]
PAIRS=(("mix400","light400"),("mix1200","light1200"),("mix1200","mix400"),("light1200","light400"))
DRAWS=np.random.default_rng(2027).integers(8,size=(4000,8))


def load_models(light,ray,out):
    src=ids.read(out/"sources.json")
    if src!=rehearsal32.signatures(light,ray):
        raise ValueError("training provenance mismatch")
    weights=ids.read(out/"weights.json")
    if weights["light400"]["sha"]!=src["g32"]:
        raise ValueError("control changed")
    nets={"X":None,"s32":spatial.decode(ids.candidate("s32")[1].read_bytes())}
    for k in ("mix","light"):
        for i in (400,1200):
            data=(out/k/"g32-391"/f"step{i}.g2").read_bytes()
            key=k+str(i)
            if ids.digest(data)!=weights[key]["sha"]:
                raise ValueError("weights changed")
            nets[key]=spatial.decode(data)
    return nets,src,weights


def support(row,k):
    if k+"_n" in row:
        return row[k+"_n"]//(3 if k in ("clip","extra_clip_x") else 1)
    return row[k.rsplit("_",1)[0]+"_n"]


def infer(net,x,mode):
    y=x if net is None else spatial.predict(net,x)
    return floats(codes(y)) if mode=="srgb8" else y


def score(d,net,mode):
    r=measure2.score(d,infer(net,d["x"],mode),infer(net,d["x0"],mode))
    return dict(values={k:r[k] for k in METRICS},support={k:support(r,k) for k in METRICS},
                gain={k:r[k+"_gain"] for k in ("moving","static","new")})


def aggregate(rows,groups,name,k):
    family={}
    for g in sorted(set(groups.values())):
        part=[rows[a][name] for a in groups if groups[a]==g]
        if all(r["support"][k]>=64 and r["values"][k] is not None for r in part):
            family[g]=float(np.mean([r["values"][k] for r in part]))
    return family


def paired(a,b,noise):
    keys=sorted(set(a)&set(b))
    gain=np.array([b[k]-a[k] for k in keys])
    ci=np.percentile(gain[DRAWS].mean(1),[2.5,97.5]).tolist() if len(keys)==8 else None
    return dict(n=len(keys),ci=ci,mean=float(gain.mean()) if keys else None,
                worst=keys[gain.argmin()] if keys else None,
                minimum=float(gain.min()) if keys else None,
                positive=bool(ci and ci[0]>max(.0001,noise)),
                protected=bool(ci and gain.min()>=-.001))


def evaluate(paths,root,nets):
    scenes=ids.read(root/"dev/manifest.json")["scenes"]
    groups={r["asset"]:r["family"] for r in scenes}
    noise=max(r.get("repeat_max",0.) for r in scenes)
    result={}
    for mode in ("fp32","srgb8"):
        rows={}
        for p in paths:
            d=fit2.npz(p)
            if mode=="srgb8":
                for k in ("x","x0"):
                    d[k]=floats(codes(d[k]))
            rows[p.stem]={name:score(d,m,mode) for name,m in nets.items()}
        family={name:{k:aggregate(rows,groups,name,k) for k in METRICS} for name in nets}
        pairs={a+"-vs-"+b:{k:paired(family[a][k],family[b][k],noise) for k in METRICS} for a,b in PAIRS}
        print(mode,[(a,round(np.mean(list(v["mae"].values())),7)) for a,v in family.items()],flush=True)
        result[mode]=dict(rows=rows,family=family,pairs=pairs,noise=noise)
    return result


def run(light,ray,out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    nets,src,weights=load_models(light,ray,out)
    neutral=light32.neutral()
    gray={name:float(np.abs(infer(m,neutral[:6],"fp32")-neutral[:6]).max()) for name,m in nets.items()}
    old=evaluate(scene2.verify("dev",ray/"dev"),ray,nets)
    new=evaluate(learn32.paths(light,"dev"),light,nets)
    return dict(development_only=True,sources=src,script=ids.sha(__file__),measure=ids.sha(measure2.__file__),
                weights=weights,gray_max=gray,ray2=old,light32=new)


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
