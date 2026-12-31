"""Target-anchored details and highlight measurements for stage.sequence."""
import numpy as np
from . import probe,stage


def regions(d,spec):
    x,y=np.moveaxis(d["world"],-1,0)
    u=((x+12)%8-4)/4
    v=((y+12)%12-6)/6
    phase=spec["phase"]
    m=d["material"]
    eye=(abs(abs(u)-.38)<.19)&(abs(v+.23)<.098)
    lip=(abs(u)<.34)&(abs(v-.38+.084*np.cos(5*u))<.086)
    yarn=np.cos(12*u)*np.sin(13*v+phase)
    pit=np.exp(-55*(v-.29*np.cos(4*u+phase))**2)
    cx,cy,radius,d2=stage._knob(spec,x,y)
    return dict(face=(m==1)&(eye|lip),skin=(m==1)&~eye&~lip,
            hair_gap=(m==2)&d["gap"],hair_strand=(m==2)&~d["gap"],
            warp=(m==3)&(yarn>.35),weft=(m==3)&(yarn<-.35),
            metal=d["metal"],pit=(m==5)&(d2>=(radius+5)**2)&(pit>.5),
            contact=d["contact"],leaf_gap=(m==6)&d["gap"],leaf=(m==6)&~d["gap"])


def highlight(mask,q,t):
    """Centroid and equivalent diameter of bright sphere pixels, in image pixels."""
    if int(mask.sum())<64:
        return None
    threshold=np.percentile(t[mask],95)
    def blob(values):
        y,x=np.where(mask&(values>=threshold))
        if len(x):
            return dict(n=len(x),x=float(x.mean()),y=float(y.mean()),width=float(2*np.sqrt(len(x)/np.pi)))
        return None
    a,b=blob(q),blob(t)
    return dict(threshold=float(threshold),target=b,estimate=a,missing=a is None,
                position=float(np.hypot(a["x"]-b["x"],a["y"]-b["y"])) if a else None,
                width=abs(a["width"]-b["width"]) if a else None)


def score(d,y,split,index):
    import measure2
    if y.shape!=d["t"].shape or not np.isfinite(y).all() or y.min()<0 or y.max()>1:
        raise ValueError("expected matching RGB frames")
    q,t=map(measure2._luma,(y,d["t"]))
    e=y-d["t"]
    l=q-t
    texture=abs(l-measure2._box(l))
    chroma=abs(e-l[...,None])
    grad=measure2._gradient(l)
    masks=regions(d,probe.recipe(split,index))
    out={}
    for key,m in masks.items():
        rec=dict(n=int(m.sum()))
        for k,value in (("mae",abs(e)),("luma",l),("chroma",chroma),("gradient",grad),("texture",texture)):
            rec[k]=float(value[m].mean()) if rec["n"] else None
        out[key]=rec
    out["glint"]=[highlight(*frame) for frame in zip(masks["metal"],q,t)]
    return out
