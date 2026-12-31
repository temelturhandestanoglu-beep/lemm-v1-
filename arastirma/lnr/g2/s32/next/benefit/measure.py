"""Paired response, traces and preservation accounting for the old domains only."""
import math
import numpy as np
import measure2 as m
from game.proof import codes,floats

MODES=("fp32","srgb8")
ALPHAS=(0.,.05,.25,.5,.75,1.)
AGES=("1","2","3_6","7p")
DRAWS=np.random.default_rng(2027).integers(8,size=(4000,8))


def code(x,mode):
    if mode not in MODES:
        raise ValueError("unknown encoding")
    return floats(codes(x)) if mode=="srgb8" else x


def direction(a,b,mask):
    """Luma and chroma are independent vectors on the common strong-target mask."""
    z,q=a[mask].astype("d"),b[mask].astype("d")
    u,v,w=(float(np.sum(t)) for t in (z*z,q*q,z*q))
    return dict(n=len(q),gain=w/v if v else None,energy=u/v if v else None,
                cosine=w/math.sqrt(u*v) if u*v else None,
                orthogonal=float(np.sqrt(np.mean((z-q*w/v)**2))) if v else None)


def features(z):
    l=m._luma(z)
    return dict(luma=l,chroma=z-l[...,None],texture=l-m._box(l))


class Scene:
    def __init__(self,d,mode):
        self.mode=mode
        self.x=code(d["x"],mode)
        self.x0=code(d["x0"],mode)
        self.d=dict(d,x=self.x,x0=self.x0)
        self.links=m._timeline(d)
        self.age,self.old=m._carry(self.d,self.links,True)
        valid=~d["hud"]
        self.b=d["t"]-self.x
        self.fb=features(self.b)
        dense=(self.b*self.b).sum(-1)>=.01**2
        self.strong=valid&dense
        self.groups=dict(all=valid,brighten=self.strong&(self.fb["luma"]>0),
                darken=self.strong&(self.fb["luma"]<0),protect=valid&~dense,
                shadow=valid&(m._luma(d["t"])<.2),black=valid&(m._luma(d["t"])<.05),
                contrast=valid&(m._gradient(m._luma(d["t"]))>.1))
        speed=np.linalg.norm(d["mv"],axis=-1)
        same=self.links[0]
        self.groups.update(static=same&(speed<=.05),moving=same&(speed>.05),
                  slow=same&(speed>.05)&(speed<=1),fast=same&(speed>1),
                  new=valid&(self.age>=1)&(self.age<=2))
        self.groups.update({"mat"+str(i):valid&(d["material"]==i) for i in range(1,7)})
        for k,span in zip(AGES,(self.age==1,self.age==2,
                          (self.age>=3)&(self.age<=6),self.age>=7)):
            self.groups["age"+k]=valid&span
        for name in ("contact","physical_shadow"):
            k="shadow" if name=="physical_shadow" else name
            if k in d:
                self.groups[name]=valid&d[k]

    def score(self,y,y0):
        for v in (y,y0):
            if v.shape!=self.x.shape or not np.isfinite(v).all() or v.max()>1 or v.min()<0:
                raise ValueError("invalid prediction")
        a=y-self.x
        error=y-self.d["t"]
        mask=self.groups["all"]
        mae=abs(error).mean(-1,dtype="d")
        fa=features(a)
        l=m._luma(error)
        per_pixel=dict(luma=abs(l),texture=abs(l-m._box(l)),chroma=abs(error-l[...,None]).mean(-1,dtype="d"),
                       gradient=m._gradient(l),effect=abs(a).mean(-1,dtype="d"),
                       clip=(((y==0)|(y==1))&(self.x>0)&(self.x<1)).mean(-1))
        values={k:m._mean(v[mask]) for k,v in per_pixel.items()}
        n={k:int(mask.sum()) for k in values}
        dirs={}
        for k,sel in self.groups.items():
            values[k]=m._mean(mae[sel])
            n[k]=int(sel.sum())
            dirs[k]=direction(a,self.b,sel&self.strong)
        for k in fa:
            dirs[k]=direction(fa[k],self.fb[k],self.strong)
        temp={}
        m._temporal(temp,self.d,error,self.links,self.age)
        m._traces(temp,self.d,y,y0,self.age,self.old)
        for k in ("flicker","surface_jump23","dark_flicker"):
            values[k]=temp[k]
            n[k]=temp[k+"_n"]
        for age in AGES:
            for name in ("ghost","reverse","background"):
                key=name+age
                for ext in (("",) if name=="background" else ("","_p95","_area")):
                    values[key+ext]=temp[key+ext]
                    n[key+ext]=temp[key+"_n"]
        decay={k:temp[k] for k in ("decay","decay_censored","ghost_decay","ghost_decay_censored",
                                    "reverse_decay","reverse_decay_censored","decay_n")}
        decay["last_visible"]=int(self.age.max())
        return dict(n=n,values=values,direction=dirs,decay=decay)


def stats(v):
    a=np.array(v,dtype=float)
    ci=None
    if len(a)==8:
        ci=np.percentile(a[DRAWS].mean(1),[2.5,97.5]).tolist()
    return dict(n=len(a),mean=float(a.mean()) if len(a) else None,ci=ci,
                minimum=float(a.min()) if len(a) else None,maximum=float(a.max()) if len(a) else None)


def series(rows,name,key,term=None):
    out={}
    for family,r in rows.items():
        row=r[name]
        if term is None:
            value,n=row["values"][key],row["n"][key]
        else:
            v=row["direction"][key]
            value,n=v[term],v["n"]
        if n>=64 and value is not None:
            out[family]=value
    return out


def classify(rows,noise):
    result={}
    for k in next(iter(rows.values()))["X"]["values"]:
        x,s=(series(rows,n,k) for n in ("X","S32"))
        families=[f for f in sorted(x) if f in s]
        b=stats([x[f]-s[f] for f in families])
        result[k]=dict(B=b,families=families,reliable=bool(b["ci"] and b["ci"][0]>max(.0001,noise)))
    return result


def paired(rows,baseline,name,key):
    x,s,y=(series(rows,n,key) for n in ("X","S32",name))
    b0=baseline[key]
    families=[f for f in b0["families"] if f in y]
    x,s,y=(np.asarray([d[k] for k in families],float) for d in (x,s,y))
    a,b=x-y,x-s
    reliable=b0["reliable"] and len(families)==8
    ratio=ci=None
    if reliable:
        ratio=float(a.mean()/b.mean())
        bb=b[DRAWS].mean(1)
        if (bb>0).all():
            ci=np.percentile(a[DRAWS].mean(1)/bb,[2.5,97.5]).tolist()
    loss=y-s
    return dict(A=stats(a),B=b0["B"],K=ratio,K_ci=ci,reliable=reliable,
                margin90=stats(a-.9*b),margin100=stats(a-b),loss=stats(loss),
                worst= families[int(loss.argmax())] if families else None,
                worst_safe=bool(len(families)==8 and loss.max()<=.001),
                passes90=bool(reliable and (a-.9*b).mean()>=0))


def summary(rows):
    first=next(iter(rows.values()))
    result={}
    for name,row in first.items():
        metrics={k:stats(list(series(rows,name,k).values())) for k in row["values"]}
        dirs={k:{t:stats(list(series(rows,name,k,t).values()))
                   for t in ("gain","energy","cosine","orthogonal")} for k in row["direction"]}
        result[name]=dict(values=metrics,direction=dirs)
    return result
