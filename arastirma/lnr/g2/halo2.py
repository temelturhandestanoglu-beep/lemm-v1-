"""One diagnostic S32 variant. No production model exports and no held-out inputs."""
import argparse
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch

import fit2
import measure2
import phase2
import scene2
import spatial


ROOT = Path(fit2.__file__).resolve().parent
PREREG = "e5bd386d71031dc5efb1c44fa2cb862da893ff5d45657e38500ba90320e3b6ab"
BASE = "e968499c9ebba05a0369bda249920172aec5b7b23c62c700eec1131950ccc33b"
NAMES = ("center", "first", "second", "full")


def negative(rng, disk):
    v,u = np.indices((24,24),dtype=float)-11.5
    a = rng.uniform(0,2*np.pi)
    u,v = u-rng.uniform(-3,3),v-rng.uniform(-3,3)
    along = u*np.cos(a)+v*np.sin(a)
    rgb = rng.uniform(.02,.95,(2,3))
    if rng.random()<.5:
        rgb[:] = rgb.mean(1,keepdims=True)
    if disk:
        r = rng.uniform(4,8)
        advance = rng.uniform(1,3)
        current = np.hypot(u,v)<r
        previous = np.hypot(u+advance*np.cos(a),v+advance*np.sin(a))<r
        revealed = previous & ~current
        background = rgb[0]*(1+.035*np.cos(along[...,None]*rng.uniform(.25,1.25)))
    else:
        current = along>=0
        revealed = np.zeros_like(current)
        background = rgb[0]
    return np.where(current[...,None],rgb[1],background).astype("f"),revealed


def train(root, out, reference):
    seed = 391
    identity = spatial.sha(b"".join((root/s/"manifest.json").read_bytes() for s in ("train","dev")))
    if identity!=reference["data_id"]:
        raise ValueError("Input identity mismatch")
    data,dev = (fit2.dataset(root,k) for k in ("train","dev"))
    torch.manual_seed(seed)
    if fit2.digest(fit2.make("s32"))!=reference["initial"]:
        raise ValueError("Wrong initialization")
    original = fit2.sample
    counter = dict(steps=0,edge=0,disk=0,revealed=0)
    digest = hashlib.sha256()
    rng2 = np.random.default_rng(630391)

    def mixed(data,rng,aligned):
        x,t,mask,age = original(data,rng,aligned)
        counter["steps"] += 1
        if counter["steps"]%2==0:
            disk = counter["steps"]%4==0
            rgb,visible = negative(rng2,disk)
            digest.update(rgb.tobytes()+visible.tobytes())
            counter["disk" if disk else "edge"] += 1
            counter["revealed"] += int(visible.sum())
            x[-1] = t[-1] = torch.from_numpy(rgb).permute(2,0,1)
            mask[-1] = True
            age[-1,0] = torch.from_numpy(visible)
        return x,t,mask,age

    # Scoped substitution only in the standalone process, using the original optimizer.
    with patch.object(fit2,"sample",mixed):
        result = fit2.train(data,dev,"s32",seed,out,identity,steps=400)
    for k in ("kind","seed","steps","aligned","drop","lr","params","pixels","initial","initial_dev"):
        if result[k]!=reference[k]:
            raise ValueError("Unmatched control: "+k)
    counter.update(seed=630391,sha256=digest.hexdigest())
    return dict(result=result,mixture=counter,curve=scene2.sha(out/"curve.json.gz"))


@torch.no_grad()
def ablations(net):
    variants = {}
    for key in NAMES:
        model = deepcopy(net).eval()
        for name in ("first","second"):
            if key not in (name,"full"):
                weight = getattr(model,name).weight
                # All taps now see the same pixel. Preserve each filter's DC response.
                total = weight.sum((2,3))
                weight.zero_()
                weight[:,:,1,1] = total
        variants[key] = lambda x,m=model: spatial.predict(m,x)
    return variants


def decompose(values):
    c,f,s,b = (float(values[key]) for key in NAMES)
    first = .5*((f-c)+(b-s))
    second = .5*((s-c)+(b-f))
    if abs(c+first+second-b)>1e-9:
        raise ValueError("Non-additive result")
    return dict(values=values,first_contribution=first,second_contribution=second,
                interaction=b-f-s+c)


def peaks(variants,phase):
    names,x,d = phase2._cases(36)
    pad = np.pad(x,((0,0),(0,4),(0,4),(0,0)),mode="edge")
    area = np.s_[:,6:30,6:30]
    d = d[area]
    profiles = {}
    for key,fn in variants.items():
        err = measure2._luma(fn(pad)[area])-measure2._luma(x[area])
        profile = np.zeros_like(err,dtype="d")
        for sign in (-1,1):
            plateau = sign*d>6
            bias = (err*plateau).sum((1,2))/plateau.sum((1,2))
            side = (sign*d>0)&(abs(d)<=6)
            profile += np.where(side,err-bias[:,None,None],0)
        profiles[key] = profile
    result = {}
    for name,sign in (("bright",1),("dark",-1)):
        index = np.unravel_index(np.argmax(sign*profiles["full"]),d.shape)
        values = {k:float(sign*p[index]) for k,p in profiles.items()}
        if abs(values["full"]-phase[name+"_peak"])>1e-6:
            raise ValueError("Disagreement with phase sweep")
        result[name] = dict(case=names[index[0]],distance=float(d[index]),
                            row=int(index[1]),col=int(index[2]),**decompose(values))
    return result


def edge_error(d,y):
    neighborhood = measure2._neighbors(measure2._luma(d["x"]))
    edge = (~d["hud"]) & (np.maximum.reduce(neighborhood)-np.minimum.reduce(neighborhood)>=.1)
    e = measure2._luma(y-d["t"])[edge]
    return dict(edge_n=int(edge.sum()),edge_bright=float(np.maximum(e,0).mean()),
                edge_dark=float(np.maximum(-e,0).mean()))


def support(d,y,y0):
    age,old = measure2._carry(d,measure2._timeline(d),True)
    direction = old-d["t0"]
    norm = np.linalg.norm(direction,axis=-1)
    mask = (age==1)&~d["changed"]&(np.max(abs(d["t"]-d["t0"]),-1)<=1e-5)&(norm>=.02)
    changed = np.any(d["x"]!=d["x0"],-1)
    three = np.logical_or.reduce(measure2._neighbors(changed))
    five = np.logical_or.reduce(measure2._neighbors(three))
    projection = ((y-y0)*direction).sum(-1)/np.maximum(norm,.02)
    groups = dict(center=changed,inner=three&~changed,outer=five&~three,none=~five)
    result = {}
    for name,area in groups.items():
        m = mask&area
        result[name] = dict(n=int(m.sum()),max_rgb=float(np.max(abs(y-y0)[m],initial=0)),
                            ghost_sum=float(np.maximum(projection[m],0).sum(dtype="d")),
                            reverse_sum=float(np.maximum(-projection[m],0).sum(dtype="d")))
    return result


def diagnose(paths,model):
    variants = ablations(model)
    phase = phase2.sweep(variants["full"])
    cases = {}
    fields = ("ghost1","reverse1","edge_bright","edge_dark")
    for path in paths:
        d = fit2.npz(path)
        stats = {}
        for name,fn in variants.items():
            y,y0 = fn(d["x"]),fn(d["x0"])
            stats[name] = dict(**measure2.score(d,y,y0),**edge_error(d,y))
        layers = {k:decompose({n:s[k] for n,s in stats.items()}) for k in fields}
        trace = support(d,y,y0)
        if sum(v["n"] for v in trace.values())!=stats["full"]["ghost1_n"]:
            raise ValueError("Mask mismatch")
        cases[path.stem] = dict(score=stats["full"],layers=layers,support=trace)
    avg = {k:decompose({n:float(np.mean([c["layers"][k]["values"][n] for c in cases.values()]))
                        for n in NAMES}) for k in fields}
    return dict(phase=phase,peaks=peaks(variants,phase),scenes=cases,layers=avg)


def main(root,out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    control = json.loads((ROOT/"evidence/training.json").read_text())["s32-391"]
    base = ROOT/"models/s32.g2"
    if scene2.sha(base)!=BASE or control["best"]!=BASE:
        raise ValueError("Expected original seed-391 control")
    if scene2.sha(Path(__file__).parent/"docs/hale-on-kayit.md")!=PREREG:
        raise ValueError("Registration mismatch")
    history = train(root,out,control)
    paths = scene2.verify("dev",root/"dev")
    raw = {}
    for path in paths:
        d = fit2.npz(path)
        raw[path.stem] = dict(score=dict(**measure2.score(d,d["x"],d["x0"]),**edge_error(d,d["x"])))
    data = dict(registration=PREREG,control=control,training=history,split="dev",
                families=2,sufficient=False,diagnostic=True,raw=dict(scenes=raw))
    for name,weights in (("baseline",base),("mixed",out/"best.g2")):
        data[name] = diagnose(paths,spatial.decode(weights.read_bytes()))
    for key in ("raw","baseline","mixed"):
        rows = [c["score"] for c in data[key]["scenes"].values()]
        data[key]["average"] = {k:float(np.mean([r[k] for r in rows]))
                                for k in rows[0] if all(r[k] is not None for r in rows)}
    with (out/"hale.json.gz").open("xb") as f:
        f.write(gzip.compress(json.dumps(data,allow_nan=False).encode(),mtime=0))
    print(history,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    main(args.root,args.out)
