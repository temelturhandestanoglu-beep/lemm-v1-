"""Offline strength sweeps. No test-time or per-scene alpha adjustment."""
import argparse
from pathlib import Path

import numpy as np
import torch

import fit2,phase2,pnet,radiance,scene2
from benefit import base,measure as m
from identity import sha
from . import paired,quick


TRACES = tuple(key+ext for key in quick.AGES for ext in ("","_area","_p95"))
METRICS = ("all","moving","mat4","mat5",*TRACES)
NAMES = ("S32","R42")


def choose(g,y):
    if not np.isfinite([g,y]).all() or g==0:
        raise ValueError("undefined dev gain ratio")
    return float(np.clip(y/g,0,1))


def average(dev):
    families = {}
    for k,r in dev.items():
        families.setdefault(k.rsplit("-",1)[0],[]).append(r)
    return {name:float(np.mean([np.mean([v[name] for v in r]) for r in families.values()]))
            for name in next(iter(dev.values()))}


def gain(x,t,y,mask):
    b = t-x
    return m.direction(y-x,b,mask&((b*b).sum(-1)>=.01**2))["gain"]


def alignment(nets):
    files = scene2.verify("dev",base.RAY/"dev")
    def sample(alpha=None):
        data = {k:{} for k in m.MODES}
        for path in files:
            d = fit2.npz(path)
            for mode,rows in data.items():
                x = m.code(d["x"],mode)
                outputs = {k:fn(x) for k,fn in nets.items()}
                after = {k:m.code(v,mode) for k,v in outputs.items()}
                if alpha is not None:
                    for name in NAMES:
                        after[name+"_match"] = base.mix(x,outputs[name],alpha[name],mode)
                rows[path.stem] = {k:gain(x,d["t"],z,~d["hud"]) for k,z in after.items()}
        return data
    first = sample()
    g = average(first["fp32"])
    alpha = {k:choose(g[k],g["Y"]) for k in NAMES}
    out = dict(dev="ray2_dev_fp32",source=sha(base.RAY/"dev/manifest.json"),alpha=alpha)
    for mode,rows in sample(alpha).items():
        avg = average(rows)
        checks = {}
        for name in NAMES:
            noise = max(abs(average(first[mode])[k]-avg[k]) for k in ("Y",name))
            checks[name] = dict(repeat=noise,tolerance=noise+1e-6,
                   equal=abs(avg["Y"]-avg[name+"_match"])<=noise+1e-6)
        out[mode] = dict(rows=rows,first=first[mode],gains=avg,checks=checks)
    return out


def compact(row):
    return dict(values={k:row["values"][k] for k in METRICS},
                n={k:row["n"][k] for k in METRICS}, direction={"all":row["direction"]["all"]})


def measured(scene,z,z0):
    traces = {}
    m.m._traces(traces,scene.d,z,z0,scene.age,scene.old)
    mae = abs(z-scene.d["t"]).mean(-1,dtype=float)
    values,n = {},{}
    for k in METRICS:
        if k in traces:
            values[k] = traces[k]
            n[k] = traces[k.split("_p95")[0].split("_area")[0]+"_n"]
        else:
            mask = scene.groups[k]
            values[k] = m.m._mean(mae[mask])
            n[k] = int(mask.sum())
    return dict(n=n,values=values,direction={"all":m.direction(z-scene.x,scene.b,scene.strong)})


def strengths(solver):
    return {str(a):a for a in m.ALPHAS} | {"match":solver}


def halos(nets,cal,mode):
    labels,x,d = phase2._cases(36)
    x = m.code(np.pad(x,((0,0),(0,4),(0,4),(0,0)),mode="edge"),mode)
    out = {}
    for name,fn in nets.items():
        z = fn(x)
        for tag,a in strengths(cal["alpha"][name]).items() if name in NAMES else [("",1)]:
            y = base.mix(x,z,a,mode)
            rows = phase2._halos(y[:,6:30,6:30],x[:,6:30,6:30],d[:,6:30,6:30])
            out[name+tag] = dict(alpha=a,rows=rows,bright=max(r[0] for r in rows),dark=max(r[1] for r in rows))
    return dict(cases=labels,columns=phase2.ROW,models=out)


@torch.no_grad()
def cached_r42(model,x,features):
    # The archived R42 and pnet share projection.features. The per-frame
    # selector is still called on the complete uncropped tensor for R42.
    i = 0
    chunks = []
    for f in features:
        block = x[i:i+len(f)]
        a,b = (v.predict(f)[2] for v in (model.direct,model.film))
        g = model.weight(radiance.tensor(block))[:,None,None,:]
        chunks.append((b+(a-b)*g).numpy())
        i += len(f)
    if i!=len(x):
        raise ValueError("incomplete features")
    return (x+np.concatenate(chunks)).clip(0,1)


def family(scene,control,mode,solver):
    row = {}
    for name,pred in control.items():
        for k,a in strengths(solver[name]).items():
            z = base.mix(scene.x,pred[0],a,mode)
            z0 = base.mix(scene.x0,pred[1],a,mode)
            row[name+k] = measured(scene,z,z0)
    return row


def summarize(rows,mode,cal):
    out = {}
    g_y = paired.score(rows,"Y","all","gain")
    for k in next(iter(rows.values())):
        z = {s:paired.score(rows,k,s) for s in METRICS}
        direction = {s:paired.score(rows,k,"all",s) for s in ("gain","energy","cosine","orthogonal")}
        q = dict(metrics=z,direction=direction)
        if k.endswith("match"):
            ref = k[:-5]
            test = cal[mode]["checks"][ref]
            g = direction["gain"]
            q.update(tolerance=test["tolerance"],
                     regression_equal=bool(g_y["n"]>=8 and g["n"]>=8
                              and abs(g_y["mean"]-g["mean"])<=test["tolerance"]),
                     dev_equal=test["equal"],paired={s:paired.delta(rows,"Y",k,s) for s in METRICS})
            q["same_power"] = q["regression_equal"] and test["equal"]
        out[k] = q
    return out


def run(path, report, cache=None):
    torch.set_num_threads(1)
    path = Path(path)
    tag = sha(path)
    evidence = base.load(Path(report))
    if (evidence["model"]!=tag or evidence["sources"]["pnet"]!=sha(pnet.__file__) or
            not evidence["regression_only"] or evidence["archives"]!=quick.ARCHIVES):
        raise ValueError("unverified regression companion")
    net = pnet.load(path)
    r42 = radiance.load(quick.NEXT/"models/r42.lnr")
    nets = {"S32":base.net("s32"),"R42":lambda x:radiance.infer(r42,x),"Y":lambda x:pnet.infer(net,x)}
    dev = alignment(nets)
    print("dev",dev["alpha"],dev["fp32"]["gains"],flush=True)
    sets = {}
    for domain,mode,key,name,_,ids,scene,row,a,b in quick.prepare() if cache is None else cache:
        if evidence["files"][domain]!=ids:
            raise ValueError("raw data mismatch")
        pred = {"S32":(nets["S32"](scene.x),nets["S32"](scene.x0)),
                "R42":(cached_r42(r42,scene.x,a),cached_r42(r42,scene.x0,b))}
        values = family(scene,pred,mode,dev["alpha"])
        for ctrl in NAMES:
            if values[ctrl+"1.0"]!=compact(row[ctrl]) or values[ctrl+"0.0"]!=compact(row["X"]):
                raise ValueError("archived endpoint mismatch "+ctrl+" "+key+" "+name)
        values["Y"] = compact(evidence["sets"][key]["rows"][name]["Y"])
        out = sets.setdefault(key,dict(rows={}))
        out["rows"][name]=values
        if len(out["rows"])==len(ids):
            out["summary"] = summarize(out["rows"],mode,dev)
            print(key,{n:out["summary"][n+"match"]["same_power"] for n in NAMES},flush=True)
    if tag!=sha(path) or len(sets)!=4 or any("summary" not in t for t in sets.values()):
        raise ValueError("incomplete regression")
    return dict(model=tag,companion=sha(report),alignment=dev,sets=sets,regression_only=True,
                halos={mode:halos(nets,dev,mode) for mode in m.MODES},
                tools=dict(power=sha(__file__),quick=sha(quick.__file__),candidate=sha(pnet.__file__),
                           paired=sha(paired.__file__),halo=sha(phase2.__file__)))


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    for k in ("model","report","out"):
        cli.add_argument(k,type=Path)
    args=cli.parse_args()
    if args.out.exists():
        raise FileExistsError(args.out)
    base.save(args.out,run(args.model,args.report))
