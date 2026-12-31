"""P1 controlled preservation diagnostic. Clean synthetic inputs only."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path

if __name__ == "__main__":
    for library in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[library] = "1"

import numpy as np


PROTOCOL = "e9fbf1966505e7ae6bd165654b8ce388d7f7b02f13639f387ae217ffac87ed81"
C = 22 + np.r_[0., np.arange(17)/4., np.arange(15,-1,-1)/4., 0.]
X = np.arange(48)
L = np.array([.2126,.7152,.0722])
CASES = {
    "skin_line": ([.56,.30,.19], [.10,.055,.036], 2.25, 1.),
    "skin_lip": ([.23,.105,.075], [.32,.035,.042], 3.5, 2.),
    "hair_dark": ([.73,.68,.59], [.025,.014,.009], 1.25, 1.),
    "hair_rim": ([.012,.016,.025], [.81,.64,.43], 2., 1.),
    "cloth_yarn": ([.08,.13,.19], [.39,.54,.73], 1.5, 1.),
    "cloth_fold": ([.36,.16,.05], [.12,.035,.018], 5., 3.),
    "metal_narrow": ([.08,.09,.12], [.995,.97,.93], 4., 2.5),
    "metal_broad": ([.08,.09,.12], [.67,.69,.72], 9., 7.5),
    "stone_crack": ([.19,.17,.13], [.006,.005,.004], 1.5, 1.),
    "stone_shadow": ([.061,.055,.048], [.004,.003,.002], 4.25, 2.5),
    "plant_tip": ([.48,.59,.72], [.035,.19,.019], .75, .5),
    "plant_translucent": ([.48,.59,.72], [.27,.44,.39], 2.5, 1.5),
}
MODELS = ("raw","color","A1","refit","s32","F")
EDGES = ("left","right","center")
RAMPS = ("left_transition","right_transition")


def chart(w,r):
    d = np.abs(X-C[:,None])
    return (.5+(w/2-d)/r).clip(0,1), d <= (w+r)/2+5


def images(case):
    b,a,w,r = case
    q,_ = chart(w,r)
    q = np.vstack([q,np.zeros_like(X),np.ones_like(X)])
    color = b + q[...,None]*(np.array(a)-b)
    return np.repeat(color[:,None],20,axis=1).astype("f")


def trace(q,region):
    """Each row is independent. A missing crossing is never assigned width zero."""
    def crossing(level):
        z = np.where(np.abs(q-level)<=1.e-6,level,q)
        high = (z>=level) & region

        def edge(t,hit):
            i = np.argmax(hit,axis=-1)
            inside = np.take_along_axis(t,i[...,None],-1)[...,0]
            outside = np.take_along_axis(t,(i-1)[...,None],-1)[...,0]
            ok = (i>0) & (outside<level) & (inside>=level)
            fraction = np.divide(inside-level,inside-outside,where=ok,out=np.zeros_like(inside))
            return np.where(ok,i-fraction,np.nan)

        return edge(z,high), len(X)-1-edge(z[...,::-1], high[...,::-1])

    lo,ro = crossing(.1)
    li,ri = crossing(.9)
    left,right = crossing(.5)
    mass = np.where(region,np.maximum(q,0.),0.)
    area = mass.sum(-1)
    centroid = np.divide((mass*X).sum(-1),area,where=area>0,out=np.full_like(area,np.nan))
    high = (q>=.5-1.e-6) & region
    runs = (high & ~np.roll(high,1,-1)).sum(-1)
    valid = np.isfinite(area)
    return dict(left=left,right=right,center=.5*(left+right),width=right-left,
                left_transition=li-lo,right_transition=ro-ri,area=area,centroid=centroid,
                runs=np.where(valid,runs,np.nan),peak=np.where(region,q,-np.inf).max(-1))


def summarize(values):
    ok = np.isfinite(values)
    n = int(ok.sum())
    out = dict(n=n,mean=None,mae=None,max_abs=None)
    if n:
        a = values[ok]
        out.update(mean=float(a.mean()),mae=float(np.abs(a).mean()),max_abs=float(np.abs(a).max()))
    return out


def paired(target,result):
    error = result-target
    ok = np.isfinite(error)
    t,y = np.isfinite(target),np.isfinite(result)
    out = summarize(error)
    out.update(total=int(target.size),target_n=int(t.sum()),missing_n=int((t&~y).sum()),
               extra_n=int((~t&y).sum()),over_point1_n=int((np.abs(error)>.1).sum()))
    if out["n"]:
        k,i = np.unravel_index(np.nanargmax(np.abs(error)),error.shape)
        out.update(worst_frame=int(k),worst_row=int(i)+4,worst_signed=float(error[k,i]))
    counts = ok.sum(-1)
    out["per_frame_n"] = counts.tolist()
    out["per_frame_mean"] = [float(a/n) if n else None for a,n in zip(np.nansum(error,-1),counts)]
    return out


def plate(mask,diff):
    rgb = diff[mask]
    dl = rgb@L
    out = summarize(dl)
    chroma = rgb-dl[:,None]
    out.update(positive_peak=float(dl.max(initial=0)),negative_peak=float(dl.min(initial=0)),
               positive_n=int((dl>.001).sum()),negative_n=int((dl<-.001).sum()),
               chroma=summarize(chroma))
    return out


def measure(x,y,case):
    q,mask = chart(*case[-2:])
    for img in (x,y):
        if (img.shape!=(len(C)+2,20,48,3) or not np.isfinite(img).all()
                or img.min()<0 or img.max()>1):
            raise ValueError("Expected finite linear RGB frames and two flat controls")
    q,mask = [np.broadcast_to(a[:,None,:],(len(C),12,len(X))) for a in (q,mask)]
    x,y = x[:,4:-4].astype(float), y[:,4:-4].astype(float)
    target,result = x[:-2],y[:-2]
    d = result-target
    # Evaluate each candidate with its own independent flat-field exposures.
    def level(image):
        offset = image[-2]@L
        contrast = image[-1]@L-offset
        return image[:-2]@L-offset,contrast
    ta,tb = level(x)
    ya,yb = level(y)
    if np.min(np.abs(tb))<.01:
        raise ValueError("Target has insufficient contrast")
    qt = ta/tb
    good = (np.abs(yb)>=.01)&(tb*yb>0)
    good = np.broadcast_to(good.all(-1),mask.shape[:2])
    qy = np.divide(ya,yb,where=good[...,None],out=np.full_like(ya,np.nan))
    t = trace(qt,mask)
    p = trace(qy,mask)
    _,_,w,r = case
    truth = dict(left=C[:,None]-w/2,right=C[:,None]+w/2,center=C[:,None],
                 width=w,left_transition=.8*r,right_transition=.8*r,area=w,centroid=C[:,None])
    base = {k:summarize(t[k]-v) for k,v in truth.items()}
    for k in ("center","width"):
        for a in (t,p):
            a[k+"_jump"] = np.diff(a[k],axis=0)
    delta = {k:paired(t[k],p[k]) for k in t}
    return dict(total=int(good.size),valid_n=int(good.sum()),pixels=int(mask.sum()),
                loss_n=int((p["peak"]<.5*t["peak"]).sum()),
                double_n=int((p["runs"]>t["runs"]).sum()),
                lost_run_n=int((p["runs"]<t["runs"]).sum()),
                target_sample_error=base,error=delta,shape=summarize((qy-qt)[mask]),
                luma=summarize(d[mask]@L),rgb=summarize(d[mask]),
                clipped_channels=int(((result[mask]<=0)|(result[mask]>=1)).sum()),
                flat_bg=summarize((y[-2]-x[-2])@L),flat_fg=summarize((y[-1]-x[-1])@L),
                outside=plate(mask&(q==0),result-y[-2]),inside=plate(mask&(q==1),result-y[-1]))


def aggregate(rows):
    pairs = [d["error"] for d in rows]
    def worst(*names):
        return max((p[k]["max_abs"] for p in pairs for k in names if p[k]["n"]),default=None)
    def over(*names):
        return sum(p[k]["over_point1_n"] for p in pairs for k in names)
    def missing(*names):
        return sum(p[k]["missing_n"] for p in pairs for k in names)
    def total(name):
        return sum(d[name] for d in rows)
    return dict(rows=total("total"),calibrated=total("valid_n"),pixels=total("pixels"),
                position=worst(*EDGES),center=worst("center"),width=worst("width"),
                transition=worst(*RAMPS),centroid=worst("centroid"),
                position_over=over(*EDGES),width_over=over("width"),transition_over=over(*RAMPS),
                width_missing=missing("width"),transition_missing=missing(*RAMPS),
                double=total("double_n"),loss=total("loss_n"),lost_runs=total("lost_run_n"),
                center_jump=worst("center_jump"),width_jump=worst("width_jump"),
                clip=total("clipped_channels"),rgb_mae=max(d["rgb"]["mae"] for d in rows),
                halo_positive=max(d["outside"]["positive_peak"] for d in rows),
                halo_negative=min(d["outside"]["negative_peak"] for d in rows))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(out):
    import torch
    import phase2
    import evaluate2
    torch.set_num_threads(1)
    prereg = Path(__file__).parent/"docs/profil-onkayit.md"
    if digest(prereg)!=PROTOCOL:
        raise ValueError("Unexpected P1 protocol")
    fns = evaluate2.methods("s32")
    weights = {k:digest(evaluate2.MODELS/f) for k,f in
               (("refit","refit.npz"),("F","fast.g2"),("s32","s32.g2"),("color","color.json"))}
    weights["A1"] = phase2.A1_ID
    inputs = {}
    results = {}
    for name,case in CASES.items():
        for axis in ("x","y"):
            x = images(case)
            def orient(a):
                return a if axis=="x" else a.swapaxes(1,2)
            source = np.ascontiguousarray(orient(x))
            key = name+"_"+axis
            inputs[key] = hashlib.sha256(source.tobytes()).hexdigest()
            results[key] = {k:measure(x,orient(fns[k](source.copy())),case) for k in MODELS}
    groups = list(dict.fromkeys(k.split("_")[0] for k in CASES))
    by_group = {g:{m:aggregate([row[m] for k,row in results.items() if k.startswith(g+"_")])
                   for m in MODELS} for g in groups}
    summary = {m:aggregate([row[m] for row in results.values()]) for m in MODELS}
    record = dict(protocol=PROTOCOL,script=digest(Path(__file__)),weights=weights,
                  input_sha256=inputs,cases=CASES,centers=C.tolist(),by_group=by_group,results=results)
    encoded = json.dumps(record,allow_nan=False,separators=(",",":")).encode()
    out.mkdir(parents=True,exist_ok=False)
    data = out/"profile2.json.gz"
    data.write_bytes(gzip.compress(encoded,mtime=0))
    manifest = dict(protocol=PROTOCOL,archive=digest(data),summary=summary,
                    independent_families=1,quality_eligible=False)
    (out/"profile2-summary.json").write_text(json.dumps(manifest,indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    run(parser.parse_args().out)
