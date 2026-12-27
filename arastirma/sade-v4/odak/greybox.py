"""Her pikselde tek ortak kayma. Faz sıfırda kutu içinde tam aritmetik alt ve üst sınırlar."""
from fractions import Fraction as F
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import sys

sys.dont_write_bytecode=True
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[key]="1"

import numpy as np
import calibration as c
import rgbprojection as rgb

D=Path(__file__).resolve().parent
OUT=D/"evidence/greybox.json"
LEVELS=("7.46","7.38")
TARGETS=("N3","N1","X","Q")
PIXELS=32*108*108
B=10**14
DIGITS=11


def inputs():
    return {**c.sources(),**{name:c.digest(D/name) for name in
            ("greybox.py","test_greybox.py","rgbprojection.py")}}


def load(folder):
    pins=json.loads((D.parent/"koruma/pins.json").read_text())
    x,_,q,n1,n3=np.concatenate([np.stack(c.read(folder,s,pins)) for s in c.STYLES],axis=1)
    assert x.shape==(len(c.STYLES)*PIXELS,3)
    data=np.stack([v-q for v in (n3,n1,x)])
    assert np.isfinite(data).all() and np.array_equal(data,data.astype(np.int64))
    diff=data.astype(np.int64)
    return q.astype(np.int64),diff


def bounds5(q):
    # Girişler tam kod. 0,6 = 3/5 ve 14 = 70/5 ile kesirsiz eşdeğer.
    assert q.dtype==np.int64 and q.ndim==2 and q.shape[1]==3 and q.min()>=0 and q.max()<=255
    v=5*q
    cap=np.minimum(70,np.minimum(v,1275-v))
    lo=-np.minimum(cap,np.maximum(v-3,0))
    hi=np.minimum(cap,np.maximum(1275-v-3,0))
    a,b=rgb.bounds(q/255.)
    np.testing.assert_allclose(lo,1275.*a,rtol=0.,atol=1.e-11)
    np.testing.assert_allclose(hi,1275.*b,rtol=0.,atol=1.e-11)
    return lo.max(1),hi.min(1)


def solve(u,sq,lo,hi,level):
    # İlk iki koşulu eşitle. Üçüncünün gevşekliğini tam aritmetikle ayrıca denetle.
    goal=np.array([level**2,14.03**2])
    lam=np.array([1.,.5])
    sign=np.array([1.,-1.])
    def evaluate(v):
        k=1.+sign@v
        if k<=0. or v.min()<0.:return None
        g=np.clip((u[0]+v[0]*u[1]-v[1]*u[2])/k,lo,hi)
        f=(g@g-2.*(u[1:3]@g))/len(g)+sq[1:3]
        residual=sign*(f-goal)+5.e-11
        return residual,g,k
    for it in range(24):
        res,g,k=evaluate(lam)
        if np.max(abs(res))<1.e-12:return lam,it
        r=(g-u[1:3])*sign[:,None]
        r[:,(g<=lo)|(g>=hi)]=0.
        m=(2./(len(g)*k))*(r@r.T)
        step=np.linalg.solve(m,res)
        for power in range(20):
            candidate=lam+step*(.5**power)
            z=evaluate(candidate)
            if z is not None and np.linalg.norm(z[0])<np.linalg.norm(res):
                lam=candidate
                break
        else:raise ArithmeticError("Adım küçültülemedi")
    raise ArithmeticError("Etkin koşullar çözülemedi")


def minimum(sums,lo,hi,nums,base=B):
    # g = G/D. sums[i] üç kanalın fark toplamı, i = N3, N1, X.
    assert len(nums)==3 and all(type(t) is int and t>=0 for t in nums)
    a,b,d=nums
    K=base+a-b-d
    if K<=0:raise ValueError("Pozitif eğrilik gerekli")
    assert sums.dtype==np.int64 and sums.shape==(3,len(lo)) and np.max(abs(sums))<=765
    assert lo.dtype==hi.dtype==np.int64 and np.all((-70<=lo)&(lo<=hi)&(hi<=70))
    assert max(5*765*(base+a+b),3*K*70)<2**63
    v=5*(base*sums[0]+a*sums[1]-b*sums[2])
    g=np.clip(v,3*K*lo,3*K*hi)
    assert np.all(3*K*lo<=g) and np.all(g<=3*K*hi)
    return g,15*K


def moments(g,diff):
    # Kareler ve karma çarpımlar int64 aralığını aşabiliyor.
    w=g.tolist()
    return dict(size=len(g),g2=sum(z*z for z in w),
                cross=[sum(z*t for z,t in zip(w,row.sum(1).tolist(),strict=True))for row in diff],
                total=[int((row*row).sum())for row in diff],
                sha256=hashlib.sha256(g.astype("<i8",copy=False).tobytes()).hexdigest())


def squared(m,den):
    n=m["size"]
    return [F(m["g2"],n*den**2)+F(h,3*n)-F(2*t,3*n*den)
            for t,h in zip(m["cross"]+[0],m["total"]+[0],strict=True)]


def endpoint(x,upper):
    # Karekökü dışarı doğru yuvarla. Tam sayı denetimi, ikili kayan noktadan bağımsız.
    scale=10**DIGITS
    v=x.numerator*scale**2
    value=math.isqrt(v//x.denominator)
    if upper and value**2*x.denominator<v:value+=1
    return f"{value//scale}.{value%scale:0{DIGITS}d}"


def certificate(level,nums,stats):
    a,b,d=nums
    K=B+a-b-d
    assert K>0 and len(nums)==3 and all(type(w)is int and w>=0 for w in nums)
    den=15*K
    by_style={}
    for s in c.STYLES:
        m=stats[s]
        assert m["size"]==PIXELS and len(m["sha256"])==64
        assert len(m["total"])==len(m["cross"])==3
        by_style[s]=squared(m,den)
    total=[sum(v)/len(c.STYLES) for v in zip(*by_style.values(),strict=True)]
    assert all(v>=0 for v in total)
    obj,n1,x,q=total
    slack=[F(level)**2-n1,x-F("14.03")**2,q-F("1.94")**2]
    # Uygun tanık aynı zamanda Lagrange fonksiyonunun kutudaki tam en küçük noktası.
    assert min(slack)>=0
    gap=sum(F(w,B)*t for w,t in zip(nums,slack,strict=True))
    lower=obj-gap
    assert 0<=gap<F(1,10**9) and lower>=0
    return dict(k=str(F(K,B)),denominator=den,slack_squared=list(map(str,slack)),
                lower_squared=str(lower),upper_squared=str(obj),gap_squared=str(gap),
                rms_interval=[endpoint(lower,False),endpoint(obj,True)],
                rms=[math.sqrt(t)for t in total],
                styles={s:[math.sqrt(t)for t in vals]for s,vals in by_style.items()})


def compute(q,diff,box,level,nums):
    lo,hi=box
    g,den=minimum(diff.sum(2),lo,hi,nums)
    low=g==(den//5)*lo
    high=g==(den//5)*hi
    counts=dict(locked=int((lo==hi).sum()),lower=int((low&~high).sum()),
                upper=int((high&~low).sum()),interior=int((~low&~high).sum()))
    stats={}
    for i,s in enumerate(c.STYLES):
        region=slice(i*PIXELS,(i+1)*PIXELS)
        stats[s]=moments(g[region],diff[:,region])
    cert=certificate(level,nums,stats)
    # İşlem yoluyla ikinci denetim. Kanıtın kendisi kesirlerde kalır.
    shift=np.broadcast_to((g/den)[:,None],q.shape)
    final=255.*rgb.protect(q/255.,shift/255.)
    np.testing.assert_allclose(final,shift,rtol=0.,atol=1.e-11)
    out=[np.sqrt(np.mean((final-v)**2)) for v in diff]+[np.sqrt(np.mean(final**2))]
    np.testing.assert_allclose(out,cert["rms"],rtol=0.,atol=1.e-10)
    return dict(numerators=nums,counts=counts,moments=stats,certificate=cert)


def verify(doc,folder=None):
    assert doc["inputs"]==inputs() and doc["phase"]==0 and doc["tiles"]==96
    assert doc["strength"]==3. and doc["pixels"]==PIXELS*len(c.STYLES)
    assert doc["order"]==list(TARGETS) and doc["base"]==B and doc["floors"]==[14.03,1.94]
    assert tuple(doc["levels"])==LEVELS
    if folder is not None:
        q,diff=load(folder)
        box=bounds5(q)
    for level,row in doc["levels"].items():
        assert tuple(row["moments"])==c.STYLES
        assert sum(row["counts"].values())==doc["pixels"] and min(row["counts"].values())>=0
        assert row["certificate"]==certificate(level,row["numerators"],row["moments"])
        if folder is not None:
            assert row==compute(q,diff,box,level,row["numerators"])
    assert F(doc["levels"]["7.46"]["certificate"]["upper_squared"])<=F(
             doc["levels"]["7.38"]["certificate"]["lower_squared"])


def run(folder):
    hashes=inputs()
    q,diff=load(folder)
    box=bounds5(q)
    u=diff.mean(2)
    sq=np.mean(diff**2,axis=(1,2))
    levels={}
    for level in LEVELS:
        lam,_=solve(u,sq,box[0]/5.,box[1]/5.,float(level))
        nums=[round(float(t)*B) for t in lam]+[0]
        levels[level]=compute(q,diff,box,level,nums)
    doc=dict(inputs=hashes,phase=0,tiles=96,strength=3.,pixels=len(q),order=list(TARGETS),
             base=B,floors=[14.03,1.94],levels=levels)
    verify(doc)
    return doc


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    parser=argparse.ArgumentParser(description=__doc__)
    opts=parser.add_mutually_exclusive_group()
    opts.add_argument("data",nargs="?",type=Path)
    opts.add_argument("--check",metavar="DATA",type=Path)
    args=parser.parse_args()
    if args.data:OUT.write_text(json.dumps(run(args.data),indent=1,allow_nan=False)+"\n")
    doc=json.loads(OUT.read_text())
    verify(doc,args.check)
    for level,row in doc["levels"].items():
        r=row["certificate"]
        print(level,*r["rms_interval"],"aralık, kod²",float(F(r["gap_squared"])),row["counts"])
