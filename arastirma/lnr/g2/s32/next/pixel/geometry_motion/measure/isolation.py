"""Orthographic diagnostic. Keep near surfaces out of the camera fit at all iterations."""
import argparse
from pathlib import Path
import numpy as np
import visibility,gmnet
from benefit import base
from identity import sha
from . import learn_visibility as learner,boundary
from . import disocclusion as openings
from .inputs import previous


def isolated(depth,v):
    n,h,w=depth.shape
    y,x=np.indices((h,w),dtype="d")
    result=np.full_like(depth,np.nan)
    for k in range(n):
        valid=np.isfinite(v[k]).all(-1)&np.isfinite(depth[k])&(depth[k]>0)
        if valid.sum()<64:
            continue
        d=depth[k][valid]
        p=np.stack((x[valid]/w,y[valid]/h,d/d.mean()-1,np.ones_like(d)),-1)
        target=v[k][valid]
        keep=d>=np.quantile(d,.25)
        weight=keep.astype("d")
        for _ in range(3):
            a=np.linalg.lstsq(p*weight[:,None],target*weight[:,None],rcond=.004)[0]
            err=np.linalg.norm(p@a-target,axis=-1)
            weight=keep/(1.+np.square(err/.25))**.5
        result[k][valid]=err
    return result


def predictions(geo,x,where,spec):
    d,v,p,z=geo
    standard=next(boundary.predictions(x,spec))[1]
    err=isolated(d,v)
    before=previous(err)
    before[0]=np.nan
    speed=previous(np.linalg.norm(v,axis=-1))
    frame=np.arange(len(v))[:,None,None]
    camera=err[where]<.5
    score=weight=0.
    for y,i,_,w,blocked in gmnet.footprint(v,p,z):
        ix=frame,y,i
        moving=(before[ix]>.5)&(speed[ix]>.05)
        valid=np.isfinite(before[ix])
        front=w*(p[ix]<z-(1.e-5+.03*z))
        score=score+(front*moving)[where]
        weight=weight+(front*valid)[where]
    yield "linear",standard
    for vote in (.35,.50,.65):
        strong=camera&(score>vote)
        yield f"extend-{vote:g}",strong|standard
        yield f"shadow-{vote:g}",np.where(camera&(weight>0.),strong,standard)
        yield f"back-{vote:g}",np.where(camera&(score>0.),strong,standard)
        # A strong and coherent depth discontinuity with an independently
        # moving front surface may have only one valid previous flow tap.
        yield f"center-{vote:g}",(camera&(score>0.)&(x[:,4]>vote))|standard


def run(path):
    ref=base.load(path)
    if not ref["dev_only"] or ref["source"]["learn_visibility.py"]!=sha(learner.__file__):
        raise ValueError("unknown estimator")
    rows={}
    for domain,name,geo,eligible,hidden,mixed in learner.data("dev"):
        x,where,observed=learner.features(geo)
        moving=np.linalg.norm(geo[1],axis=-1)>.05
        groups=dict(all=eligible,mixed=mixed,interior=eligible&~mixed,
                    motion=eligible&moving,static=eligible&~moving)
        out={}
        for key,estimate in predictions(geo,x,where,ref["models"]["linear"]):
            positive=np.zeros_like(eligible)
            positive[where]=estimate
            counts={k:visibility.confusion(v,hidden,positive,observed) for k,v in groups.items()}
            if key=="linear" and counts!=ref["rows"][domain][name][key]["groups"]:
                raise ValueError("linear replay changed")
            out[key]=dict(groups=counts,frames=int(eligible.any((1,2)).sum()))
        rows.setdefault(domain,{})[name]=out
    summary=openings.summarize(rows)
    for name in summary["ray"]:
        print(name,[(d,*(round(summary[d][name]["balanced"][metric]["mean"],5)
                      for metric in ("precision","recall"))) for d in summary],flush=True)
    return dict(dev_only=True,source=sha(__file__),boundary=sha(boundary.__file__),
                reference=sha(path),rows=rows,summary=summary)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("reference",type=Path)
    p.add_argument("out",type=Path)
    args=p.parse_args()
    base.save(args.out,run(args.reference))
