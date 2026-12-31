"""Local Taa diagnostic. No captures or file paths in the exported record."""
import argparse
import json
from pathlib import Path
import subprocess
import numpy as np
import torch

import client
from controls import train
import game_target
import game32
from game import proof
import identity
import radiance
from identity import sha,read

if __package__:
    from . import capture as cap
else:
    import capture as cap

HERE=Path(__file__).resolve().parent
OLD={("g32","easy"):"6612c12da77fd373e195964a43f511bb00e66f5b86b3a37de6bc362a2467a4b6",
     ("g32","fence"):"eabde8921fadd6d1aa0ffbd49fd677fa7f3f5e1ee47166fa3cab3373f86c6339",
     ("e32","easy"):"c3781e1c449e96436cae0a872b9c031785364acf8b8b97f1a1a8138334630956",
     ("e32","fence"):"a1c619dbe95dfc773670baa309fd646fe5babedacbf6194de0ecd4f93ce9cda3"}


def worst(a,b):
    return int(abs(a.astype("i2")-b.astype("i2")).max())


def detail(y,t):
    # Use the frozen DC/deviation split, then test registered edge slopes.
    q=game32.bands(y,t)
    a,b=map(game_target._luma,(t,y))
    n=lost=reversed_n=0
    for axis in (0,1):
        grad=np.diff(a,axis=axis)
        mask=np.abs(grad)>=.1
        ratio=np.diff(b,axis=axis)[mask]/grad[mask]
        n+=int(mask.sum())
        lost+=int((ratio<.5).sum())
        reversed_n+=int((ratio<0).sum())
    q.update(edge_loss=lost/n if n else None,edge_n=n,lost=lost,reversed_n=reversed_n)
    return q


def complete(frames):
    return len(frames)==3 and all(f["valid"] for f in frames) and all(
        len(set(values))==3 for values in ([q["frame"] for q in frames],
            [q["tick"] for q in frames],[q["hashes"]["X"] for q in frames]))


def alpha(a):
    chan={k:v[...,3] for k,v in a.items()}
    pairs=("XD","XB","TU","XY","YZ","ZP")
    return dict(range={k:[int(v.min()),int(v.max())] for k,v in chan.items()},
                max={i+j:worst(chan[i],chan[j]) for i,j in pairs},
                changed={i+j:int((chan[i]!=chan[j]).sum()) for i,j in pairs})


def historic(name,level):
    evidence=identity.EV/("target-"+name+"-"+level+".json")
    if sha(evidence)!=OLD[name,level]:
        raise ValueError("wrong historical evidence")
    matches=[p.parent/"play" for p in identity.WORK.glob("target-*/measurement.json")
             if not p.is_symlink() and sha(p)==OLD[name,level]]
    if len(matches)!=1:
        raise ValueError("historical session missing")
    data=read(evidence)
    if not data["complete"] or data["run"]["model"]!=identity.candidate(name)[0]["sha256"]:
        raise ValueError("historical identity")
    return client.g.private(matches[0]),data


def validate(folder,model,level,receipt):
    root=client.g.private(folder)
    stats=read(root/"stats.json")
    run=stats["run"]
    if (run!=read(root/"run.json") or run["level"]!="map-easy/"+level or run["route"]!=6
        or (run["width"],run["height"])!=(320,180) or run["minimum"]!=165 or run["seconds"]!=1
        or run["model"]!=model or stats["trace_sha"]!=sha(root/"frames.csv") or stats["errors"]
        or stats["counts"]["missed"] or stats["counts"]["on"]<3):
        raise ValueError("incomplete or wrong session")
    if receipt:
        result=read(root.parent/"result.json")
        text=(root/"run.log").read_text()
        if (run["binary"]!=receipt["files"]["neverball"] or result["package"]!=receipt["package"]
            or result["evaluated"]!=model or result["run"]!=run or "LNR loaded "+model+" r17 " not in text
            or "LNR evaluated "+model+" " not in text):
            raise ValueError("live model chain")
    return dict(model=model,binary=run["binary"],level=level,trace=stats["trace_sha"],
                driver=stats["driver"],counts=stats["counts"],errors=stats["errors"])


def controls():
    methods,ids=train.methods()
    for key in ("e32","p32"):
        record,path=identity.candidate(key)
        methods[key]=train.evaluate2.inference(train.spatial.decode(path.read_bytes()))
        ids[key]=record["sha256"]
    net=radiance.load(cap.MODEL)
    methods["r17"]=lambda x:radiance.infer(net,x)
    ids["r17"]=cap.PIN
    return {k:v for k,v in methods.items() if k!="X" and not k.endswith(("-947","-2027"))},ids,net


@torch.no_grad()
def measure(folder,f,pack,methods,model,live):
    index=f["frame"]
    arrays={}
    h,w=180,320
    for key in "XDBTUYZP":
        path=folder/(str(index)+key+".rgba")
        scale=2 if key in "TU" else 1
        if path.is_symlink() or sha(path)!=f["hashes"][key]:
            raise ValueError("capture changed")
        arrays[key]=np.fromfile(path,"u1").reshape(scale*h,scale*w,4)[::-1]
    x,y,z,p,t=(arrays[key][...,:3] for key in "XYZPT")
    linear=proof.floats(x)
    target=proof.floats(t).reshape(h,2,w,2,3).mean((1,3))
    l=np.pad(game_target._luma(linear),1,mode="edge")
    edge=np.ptp(np.lib.stride_tricks.sliding_window_view(l,(3,3)),axis=(-1,-2))>=.1
    if f["edge_n"]!=int(edge.sum()):
        raise ValueError("edge support")
    out={"X":linear,"live":proof.floats(y)}
    for key,fn in methods.items():
        pred=fn(linear[None].copy())[0]
        if not np.isfinite(pred).all() or pred.shape!=x.shape or pred.min()<0 or pred.max()>1:
            raise ValueError("output range")
        out[key]=proof.floats(proof.codes(pred))
    for a in (.05,.25,.5,.75):
        # Interpolate in linear light before quantizing either output.
        if a==.05:
            s32=methods["s32"](linear[None].copy())[0]
        out["alpha_"+str(a)]=proof.floats(proof.codes(linear+a*(s32-linear)))
    raw=subprocess.check_output([pack/"cpu",pack/"weights.lnr",str(w),str(h)],input=linear.tobytes())
    cpu=np.frombuffer(raw,"<f4").reshape(x.shape)
    if not np.isfinite(cpu).all() or cpu.min()<0 or cpu.max()>1:
        raise ValueError("invalid CPU")
    expected=proof.codes(cpu)
    out["r17_cpu"]=proof.floats(expected)
    for key,value in out.items():
        f["scores"][key]=game_target._metrics(value,target,edge)
    delta=(x!=y).any(-1)&(y==z).all(-1)&(z==p).all(-1)
    middle=delta[h//4:3*h//4,w//4:3*w//4]
    f.update(alpha=alpha(arrays),visible=int(delta.sum()),center=int(middle.sum()),
             hud_composited=int((y!=z).any(-1).sum()),expected_max=worst(expected,y) if live else None,
             signal=bool(x.max() and t.max()),cpu_python_max=worst(expected,proof.codes(out["r17"])),
             gate=float(model.weight(radiance.tensor(linear[None])).item()),
             band_errors={k:detail(out[k],target) for k in ("X","live","g32","s32","F","r17","r17_cpu")})
    f["valid"]=bool(f["valid"] and f["signal"] and f["cpu_python_max"]<=1 and f["visible"]>=64
                    and 64<=f["edge_n"]<=w*h-64 and f["rgb8_max"]["presented"]==0
                    and (not live or (f["center"]>=64 and f["expected_max"]<=1)))
    return f


def average(seq):
    a=seq[0]
    if isinstance(a,dict):
        return {k:average([s[k] for s in seq]) for k in a}
    return None if None in seq else float(np.mean(seq))


def group(name,sources,pack,receipt,methods,net):
    results={}
    for level in cap.LEVELS:
        live=name=="r17"
        if live:
            path=client.g.private(sources[level])
            if path.resolve().parent!=cap.HOME.resolve():
                raise ValueError("wrong capture root")
            folder=path/"run"
            status=validate(folder,cap.PIN,level,receipt)
        else:
            folder,old=historic(name,level)
            status=validate(folder,old["run"]["model"],level,None)
        frames=game_target.assess(folder)
        if not complete(frames):
            raise ValueError("incomplete captures")
        for i,f in enumerate(frames):
            if not live:
                prev=old["frames"][i]
                if any(prev[k]!=f[k] for k in ("tick","frame","hashes","edge_n","rgb8_max")):
                    raise ValueError("unmatched frozen sample")
            measure(folder,f,pack,methods,net,live)
        results[level]=dict(identity=status,frames=frames,complete=complete(frames),
            mean=average([r["scores"] for r in frames]),bands=average([r["band_errors"] for r in frames]))
    return dict(live_model=name,levels=results,complete=all(s["complete"] for s in results.values()),
        mean=average([s["mean"] for s in results.values()]),bands=average([s["bands"] for s in results.values()]))


def run(easy,fence):
    sources=dict(easy=Path(easy),fence=Path(fence))
    methods,ids,net=controls()
    groups={}
    with cap.lock(120):
        pack,receipt=client.audit(cap.MODEL)
        if receipt["spec"]["sha256"]!=cap.PIN:
            raise ValueError("not R17")
        for name in ("r17","g32","e32"):
            groups[name]=group(name,sources,pack,receipt,methods,net)
            print(name,groups[name]["complete"],{k:v["mae"] for k,v in groups[name]["mean"].items()},flush=True)
        if client.audit(cap.MODEL)[1]!=receipt:
            raise ValueError("package changed")
    hashes={k:{f["hashes"]["X"] for l in g["levels"].values() for f in l["frames"]} for k,g in groups.items()}
    files=[Path(p.__file__) for p in (cap,client,game_target,game32,proof,train,radiance)]
    files.extend([Path(__file__),HERE/"ON-KAYIT.md"])
    return dict(scope="Neverball route6 Taa only",resolution=[320,180],route=6,levels=2,
        decision="diagnostic",ci=None,physical_display=None,physical_light_target=None,
        matched_alpha=1.,matched_strength=False,alpha_endpoints={"0":"X","1":"s32"},
        model=cap.PIN,package=receipt["package"],installed=receipt["files"],rev=receipt["spec"]["rev"],
        sources={p.name:sha(p) for p in files},control_ids={k:ids[k] for k in methods},
        historical={k+"-"+l:h for (k,l),h in OLD.items()},
        same_X={k:len(hashes[k]&hashes["r17"]) for k in ("g32","e32")},
        complete=all(v["complete"] for v in groups.values()),groups=groups)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for key in ("easy","fence","out"):
        ap.add_argument("--"+key,type=Path,required=True)
    args=ap.parse_args()
    if args.out.exists():
        ap.error("choose a new output")
    d=run(args.easy,args.fence)
    with args.out.open("x") as f:
        json.dump(d,f,separators=(",",":"),allow_nan=False)
