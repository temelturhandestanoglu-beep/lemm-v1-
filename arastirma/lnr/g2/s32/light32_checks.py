"""Independent development diagnostics for Light32. No held-out inputs."""
import argparse
import json
from pathlib import Path
import numpy as np
import light32 as l
import measure2


def context(spec):
    # Change the spectral reflectance of all metal surfaces. Geometric visibility and illumination
    # remain fixed. This affects indirect light incident on nearby non-metal surfaces.
    frames=[]
    for rgb in ([.68,.14,.08],[.08,.2,.73]):
        objects=l.objects(spec,0)
        objects[objects[:,1]==4,9:12]=rgb
        cfg=np.array([*l.config(spec,0),-(l.W-1)*.5,-(l.H-1)*.5,1.],"d")
        out=np.empty((l.H,l.W,24),"f")
        if l._kernel()(objects.ctypes.data,len(objects),cfg.ctypes.data,63,l.W,l.H,out.ctypes.data):
            raise ValueError("Primary ray")
        frames.append(out[...,:6])
    diff=abs(frames[0]-frames[1])
    x=diff[...,:3].max(-1)
    t=diff[...,3:6].max(-1)
    def local(n):
        view=np.lib.stride_tricks.sliding_window_view(x,(n,n))
        return np.pad(view.max((-1,-2)),n//2,constant_values=-1)
    eligible=(local(5)==0)&(local(17)>.01)
    changed=eligible&(t>.001)
    return dict(eligible=int(eligible.sum()),different=int(changed.sum()),
                max_t=float(np.max(t[eligible],initial=0)),
                mae_floor=float(.5*diff[...,3:6][eligible].mean()) if eligible.any() else None)


def highres(spec):
    # True native sample pitches, never enlarged low-resolution pixels.
    f=[]
    for w,h in ((1920,1080),(2560,1440)):
        pitch=l.W/w
        for kind,cx,cy in (("face",*l.objects(spec,0)[np.flatnonzero(l.objects(spec,0)[:,2]==1)[0],3:5]),
                           ("center",0.,0.)):
            a=l.trace(spec,0,width=96,height=64,pitch=pitch,cx=cx,cy=cy)
            b=l.trace(spec,0,width=96,height=64,pitch=pitch,cx=cx,cy=cy)
            gap=float(np.max(abs(a-b)))
            if gap>1e-6:
                raise ValueError("Native mismatch")
            f.append(dict(viewport=[w,h],roi=kind,repeat=gap,
                          mae=float(abs(a[...,:3]-a[...,3:6]).mean())))
    return f


def tone_lookup(paths):
    # A single shared monotonic exposure mapping. Fit 256 linear bins on training pixels only.
    sums=np.zeros(256)
    weight=np.zeros(256)
    for path in paths:
        with np.load(path,allow_pickle=False) as z:
            valid=~z["hud"]
            idx=np.rint(z["x"][valid]*255).astype(int).ravel()
            sums+=np.bincount(idx,weights=z["t"][valid].ravel(),minlength=256)
            weight+=np.bincount(idx,minlength=256)
    # Weighted isotonic least squares via pool-adjacent-violators.
    stack=[]
    for k in np.flatnonzero(weight):
        stack.append((k,k,sums[k],weight[k]))
        while len(stack)>1 and stack[-2][2]/stack[-2][3]>stack[-1][2]/stack[-1][3]:
            a,b=stack[-2:]
            stack[-2:]=[(a[0],b[1],a[2]+b[2],a[3]+b[3])]
    ids,levels=[],[]
    for a,b,s,n in stack:
        ids.extend((a,b))
        levels.extend((s/n,s/n))
    return np.interp(np.arange(256),ids,levels)


def audit(d):
    l.registration(d)
    age=measure2.ages(d)
    if not np.array_equal(age,d["age"]):
        raise ValueError("Surface age mismatch")
    row=measure2.score(d,d["x"],d["x0"])
    keys=("ghost1","ghost2","ghost3_6","ghost7p","surface_jump23","dark_flicker","moving",
          "static","xpos","xneg","slow","fast","shadow","black")
    return dict(samples={k:int(row[k+"_n"]) for k in keys},
          features=[int(np.count_nonzero((d["part"]==k)&~d["hud"])) for k in range(1,11)],
          raw=float(row["mae"]),ghost1=float(row["ghost1"]),reverse1=float(row["reverse1"]))


def study(folder):
    train=l.verify("train",folder/"train")
    dev=l.verify("dev",folder/"dev")
    curve=tone_lookup(train)
    groups={}
    for split,paths in (("train",train),("dev",dev)):
        manifest=json.loads((folder/split/"manifest.json").read_text())
        specs={r["asset"]:r for r in manifest["scenes"]}
        result={}
        for path in paths:
            spec=specs[path.stem]
            with np.load(path,allow_pickle=False) as z:
                d=dict(z)
            row=audit(d)
            row["material_n"]=spec["material_n"]
            row["repeat_max"]=spec["repeat_max"]
            if split=="dev":
                lut=np.interp(d["x"]*255,np.arange(256),curve)
                row["tone_mae"]=float(abs(lut-d["t"])[~d["hud"]].mean())
                c=l.components(spec)
                row["components"]={n:float(abs(c[n]-c["x"]).mean()) for n in l.NAMES}
                row["context"]=context(spec)
                row["crops"]=highres(spec)
            result[path.stem]=row
        groups[split]=result
    rows=list(groups["dev"].values())
    return dict(source=l.source(),groups=groups,manifest_sha={s:l.sha(folder/s/"manifest.json")
                for s in ("train","dev")},dev_raw=float(np.mean([r["raw"] for r in rows])),
                dev_tone=float(np.mean([r["tone_mae"] for r in rows])))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("folder",type=Path)
    args=ap.parse_args()
    print(json.dumps(study(args.folder),indent=2,allow_nan=False))
