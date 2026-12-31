"""Matched changes. All tolerances and supports refer to pixels, not RGB channels."""
import numpy as np
from . import probe as p,stage


def predict(fn,x):
    y=np.asarray(fn(x.copy()))
    if y.shape!=x.shape or not np.isfinite(y).all() or y.min()<0 or y.max()>1:
        raise ValueError("expected matching linear RGB in [0,1]")
    return y


def difference(a,b,valid):
    a=a[valid].astype("d")
    b=b[valid].astype("d")
    dot=np.sum(a*b,axis=-1)
    norms=np.linalg.norm(b,axis=-1)
    effect=np.linalg.norm(a,axis=-1)
    strong=norms>=.01
    null=norms==0
    total=float(norms@norms)
    energy=float(effect@effect)
    mag=float(dot.sum())
    n=int(strong.sum())
    m=int(null.sum())
    return dict(n=len(a),strong=n,null=m,mae=float(abs(a-b).mean()),target=float(abs(b).mean()),
                response=float(abs(a).mean()),gain=mag/total if total else None,
                energy=energy/total if total else None,
                cosine=mag/(total*energy)**.5 if total*energy else None,
                wrong=float((dot[strong]<0).mean()) if n else None,
                missed=float((effect[strong]<.001).mean()) if n else None,
                false_response=float((effect[null]>.001).mean()) if m else None)


def _row(fn,d,other,pad):
    x,t,mask=d["x"],d["t"],d["mask"]
    y=predict(fn,x)
    swapped=x.copy()
    swapped[:,d["emitter"]]=other["x"][:,d["emitter"]]
    ys=predict(fn,swapped)
    if not 2<=pad<=32:
        raise ValueError("context radius")
    cut=slice(32-pad,56+pad)
    crop=predict(fn,x[:,cut,cut])[:,pad:pad+24,pad:pad+24]
    def diff(a):
        return a[1]-a[0]
    change=diff(t)
    out={}
    for k,name in enumerate(("all",)+p.MATERIALS):
        m=mask if not k else mask&(d["mat"][0]==k)
        out[name]=difference(diff(y),change,m)
    out["swapped"]=difference(diff(ys),change,mask)
    out["swapped"]["delta_from_own"]=float(abs(ys[:,mask]-y[:,mask]).mean())
    out["crop_max"]=float(abs(y[:,32:56,32:56]-crop).max())
    out["center_mae"]=float(abs(y[:,mask]-t[:,mask]).mean())
    out["full_mae"]=float(abs(y-t).mean())
    return out


def stats(values):
    v=np.asarray([x for x in values if x is not None],dtype=float)
    if not len(v):
        return dict(n=0,mean=None,ci=None)
    ci=None
    if len(v)==8:
        draws=np.random.default_rng(2027).integers(len(v),size=(4000,len(v)))
        ci=np.percentile(v[draws].mean(1),[2.5,97.5]).tolist()
    return dict(n=len(v),mean=float(v.mean()),ci=ci)


def evaluate(fn,split="dev",pad=31):
    if split not in ("train","dev"):
        raise ValueError("diagnostics accept train/dev only")
    neutral=[stage.neutral(k) for k in (False,True)]
    yy=predict(fn,np.stack([d["x"] for d in neutral]))
    gray=[]
    for d,y in zip(neutral,yy):
        valid=d["mask"]
        gray.append(dict(mae=float(abs(y[valid]-d["t"][valid]).mean()),
                         spread=float(np.ptp(y[valid],axis=-1).max()),
                         shadow_mae=float(abs(y[d["shadow"]]-d["t"][d["shadow"]]).mean())
                         if d["shadow"].any() else None))
    result=dict(split=split,pad=pad,neutral=gray)
    for kind in p.KINDS:
        pairs=[p.pair(split,i,kind) for i in range(8)]
        rows={family:_row(fn,pairs[i],pairs[(i+1)%8],pad)
              for i,family in enumerate(p.FAMILIES[split])}
        summary={}
        for group in ("all","swapped")+p.MATERIALS:
            summary[group]={}
            for metric in ("mae","target","response","gain","energy","cosine","wrong","missed","false_response"):
                support="strong" if metric in ("wrong","missed") else "null" if metric=="false_response" else "n"
                summary[group][metric]=stats([row[group][metric] for row in rows.values()
                                             if row[group][support]>=64])
        result[kind]=dict(rows=rows,summary=summary)
    return result
