"""Yalnız faz sıfır. Her pikselde ||(R−G,B−G)|| ≥ Q normu için alt ve üst sınırlar."""
from pathlib import Path
from fractions import Fraction as F
import argparse
import hashlib
import json
import math
import os
import sys

sys.dont_write_bytecode=True
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[k]="1"
import numpy as np
from scipy import optimize
import calibration as c
import rgbprojection as rgb
from greybox import endpoint

D=Path(__file__).resolve().parent
OUT=D/"evidence/rotbound.json"
B=10**13
M=10**12
H=10**12
PIXELS=32*108*108
N=PIXELS*3
LEVELS=("7.46","7.38")
ORDER=("N3","N1","X","Q")
PINS={
    "evidence/chromagate.json":"08b890b99c91a5c2915fc435128fbe2373f8b4b8d0aeb930656f32b1887dd8c0",
    "evidence/sparsegrey.json":"e2409a49cc85f8172ec7a9a3160536105559a7b78ed5914de20f67c77cce414a",
    "evidence/chromaloss.json":"5adf3de7fb0291ac3dfcf85e40da6cbd130852a498c8a27dc5b202a8e11edf0f",
}


def read(name):
    return json.loads((D/"evidence"/(name+".json")).read_text())


def inputs():
    out={**c.sources(),**{p:c.digest(D/p)for p in (
        "rotbound.py","test_rotbound.py","greybox.py","cell.py","chromagate.py",
        "chromaloss.py","rgbprojection.py","sparsegrey.py","groveplan.py",
        "bandbasis.py","tonalfit.py",*PINS)}}
    for k,h in PINS.items():assert out[k]==h,k
    return out


def coords(v):
    r,g,b=v.T
    return np.stack((r+g+b,r-b,r-2*g+b))


def project(z,q):
    a,b,h=z
    r=np.hypot(q[1],q[2])
    active=np.hypot(b,h)<r
    y=z.copy()
    mu=np.zeros_like(b)
    edge=active&(h==0.)
    if edge.any():
        bp=np.clip(1.5*b[edge],-r[edge],r[edge])
        y[1,edge]=bp
        y[2,edge]=np.copysign(np.sqrt(np.maximum(0.,r[edge]**2-bp**2)),q[2,edge])
        mu[edge]=np.minimum(1.,3.*(1.-abs(b[edge])/r[edge]))
    idx=active&(h!=0.)
    if idx.any():
        u=3.*b[idx]/r[idx]
        v=h[idx]/r[idx]
        t=np.maximum(abs(u)-2.,abs(v))
        for _ in range(7):
            ub=(u/(2.+t))**2
            vc=(v/t)**2
            t+=.5*(ub+vc-1.)/(ub/(2.+t)+vc/t)
        bad=abs((u/(2.+t))**2+(v/t)**2-1.)>5.e-15
        if bad.any():
            left=np.zeros(bad.sum())
            right=np.ones_like(left)
            ub,vc=u[bad],v[bad]
            for _ in range(64):
                mid=.5*(left+right)
                too_small=(ub/(2.+mid))**2+(vc/mid)**2>1.
                left=np.where(too_small,mid,left)
                right=np.where(too_small,right,mid)
            t[bad]=.5*(left+right)
        y[1,idx]=3.*b[idx]/(2.+t)
        y[2,idx]=h[idx]/t
        mu[idx]=1.-t
    return y,mu


def solve(data,level):
    v=data.astype(float)
    goal=np.square([level,14.03])+np.array([-2.e-9,2.e-9])
    def eq(lam):
        a,b=lam
        k=1.+a-b
        assert k>0
        z=(v[0]+a*v[1]-b*v[2])/k
        y,mu=project(z,v[3])
        def mse(t):
            u,vv,w=y-t
            return (2.*(u@u)+3.*(vv@vv)+w@w)/(18.*len(u))
        return np.array([mse(t) for t in v[1:3]])-goal
    res=optimize.root(eq,[.9,.35] if level>7.4 else [1.18,.5],tol=1.e-10)
    assert max(abs(res.fun))<2.e-10 and min(res.x)>0.
    return [round(float(w)*B)for w in res.x]+[0]

def centres(data,nums):
    a,b,d=nums
    assert all(type(t)is int and t>=0 for t in nums)
    K=B+a-b-d
    if K<=0:raise ValueError("İkil eğrilik pozitif olmalı")
    assert data.dtype==np.int64 and (B+a+b+d)*int(np.max(abs(data)))<2**63
    return B*data[0]+a*data[1]-b*data[2]-d*data[3],K


def witness(p,K,q):
    y,mu=project(p/K,q)
    assert np.isfinite(y).all() and np.max(abs(y))*H<2**63-1024
    assert mu.min()>=-1.e-12 and mu.max()<=1.+1.e-12
    m=np.clip(np.rint(mu*M),0.,M).astype(np.int64)
    m[(m==M)&(p[2]!=0)]=M-1
    w=np.rint(y*H).astype(np.int64)
    # Dışarı yuvarlama, ardından tam sayılarla çember koşulunu denetle.
    w[1:]=(np.sign(y[1:])*np.ceil(abs(y[1:])*H+2.)).astype(np.int64)
    return w,m


def dual_floor(p,K,m,r2):
    # Alt sınırın piksel başına 18*B katı. Bölmeler aşağı yuvarlanıyor.
    a,b,h=p.astype(object)
    t=m.astype(object)
    assert (m>=0).all() and (m<=M).all()
    hard=m==M
    assert np.all(p[2,hard]==0)
    v=K*t*r2//M+(-2*a*a)//K+(-9*M*b*b)//(K*(3*M-t))
    return v+(-M*h*h)//(K*np.where(hard,1,M-t))


def dot(u,v):
    return 2*u[0]*v[0]+3*u[1]*v[1]+u[2]*v[2]


def moments(data,p,K,w,m):
    # Koordinatların kareleri makine sözcüğüne sığmadığından Python tamsayıları kullanılır.
    n=len(m)
    total=[int(dot(v,v).sum())for v in data]
    cross=[0]*4
    norm=minimum=0
    for j in range(0,n,16384):
        r=slice(j,j+16384)
        z=w[:,r].astype(object)
        q=data[3,:,r]
        r2=q[1]**2+q[2]**2
        assert np.all(z[1]*z[1]+z[2]*z[2]>=r2.astype(object)*(H*H))
        minimum+=sum(dual_floor(p[:,r],K,m[r],r2))
        norm+=sum(dot(z,z))
        for i,v in enumerate(data):
            cross[i]+=sum(dot(z,v[:,r]))
    a,b,h=w
    v=np.stack([2*a+3*b+h,2*(a-h),2*a-3*b+h])
    digest=hashlib.sha256()
    for row in (w,m):digest.update(row.astype("<i8",copy=False).tobytes())
    return dict(total=total,cross=cross,norm=norm,minimum=minimum,sha256=digest.hexdigest(),
                radial=int((m>0).sum()),hard=int((m==M).sum()),
                below=int((v<0).sum()),above=int((v>6*255*H).sum()))


def certificate(level,nums,styles):
    a,b,d=nums
    K=B+a-b-d
    assert K>0 and all(type(v)is int and v>=0 for v in nums)
    assert tuple(styles)==c.STYLES
    rows={}
    bound=0
    for style,r in styles.items():
        assert 0<=r["hard"]<=r["radial"]<=PIXELS
        assert 0<=r["above"]+r["below"]<=PIXELS*3 and len(r["sha256"])==64
        rows[style]=[F(r["norm"]-2*H*j+H*H*t,18*PIXELS*H*H)
                     for j,t in zip(r["cross"],r["total"],strict=True)]
        bound+=r["minimum"]+sum(i*t for i,t in zip((B,a,-b,-d),r["total"],strict=True))
    total=[sum(col)/len(c.STYLES)for col in zip(*rows.values(),strict=True)]
    obj,n1,x,q=total
    limits=[F(level)**2,F("14.03")**2,F("1.94")**2]
    slack=[limits[0]-n1,x-limits[1],q-limits[2]]
    assert min(slack)>=0
    lower=F(bound,18*B*N)+sum(F(t,B)*v for t,v in zip((-a,b,d),limits,strict=True))
    gap=obj-lower
    assert lower>0 and 0<=gap<F(1,10**7),float(gap)
    return dict(k=str(F(K,B)),slack_squared=list(map(str,slack)),
                lower_squared=str(lower),upper_squared=str(obj),gap_squared=str(gap),
                interval=[endpoint(lower,False),endpoint(obj,True)],
                rms=[math.sqrt(t)for t in total],
                styles={s:[math.sqrt(t)for t in vals]for s,vals in rows.items()})


def compute(data,level,nums):
    p,K=centres(data,nums)
    w,m=witness(p,K,data[3])
    styles={}
    for j,s in enumerate(c.STYLES):
        idx=slice(j*PIXELS,(j+1)*PIXELS)
        styles[s]=moments(data[:,:,idx],p[:,idx],K,w[:,idx],m[idx])
    return dict(numerators=nums,moments=styles,certificate=certificate(level,nums,styles))


def compare(batch):
    # Yalnız kayıtlı katsayılar. Karşılaştırmalar RGB sınırlaması sonrasına ait.
    import chromagate as gate
    import cell
    sparse,old,loss=map(read,("sparsegrey","chromagate","chromaloss"))
    assert all(doc["tiles"]==96 and doc["phase"]==0 for doc in (sparse,old,loss))
    records={}
    for i,style in enumerate(c.STYLES):
        x,p,q,n1,n3=batch[i]/255.
        signals=gate.sg.scalar(x,p,q)
        vec=gate.directions(x,q)
        def chroma(v):return np.linalg.norm(cell.opp(v)*255.,axis=1)
        baseline=chroma(q)
        def add(name,r,terms,extra):
            assert r["passed"]
            z=np.column_stack([signals[k]for k in terms])
            d=(z@np.asarray(r["weights"][:len(terms)]))[:,None]+extra
            y=q+rgb.protect(q,d)
            values=gate.stats(y,x,q,n1,n3)
            np.testing.assert_allclose(values,r["measures"]["projected"][i],atol=1.e-9,rtol=0.)
            count=int(np.sum(baseline-chroma(y)>1.e-9))
            rec=records.setdefault(name,dict(rows=[],reduced=0))
            rec["rows"].append(values[[3,0,1,2]].tolist())
            rec["reduced"]+=count
            return count
        for name,row in old["experiments"].items():
            r=row["history"][-1]
            w=r["weights"]
            extra=w[-1]*vec[row["selected"]]
            if name.startswith("free/"):extra+=w[-2]*vec["s"]
            n=add("chromagate/"+name,r,gate.plan.ACTIVE,extra)
            assert n==loss["styles"][style][name]["projected"]["Q"]["reduced"]
        for name,row in sparse["methods"].items():
            if not name.startswith("free/"):continue
            r=row["attempts"][-1]
            add("sparsegrey/"+name,r,r["active"],r["weights"][-1]*vec["s"])
        del signals
    for r in records.values():
        r["rms"]=np.sqrt(np.mean(np.square(r["rows"]),axis=0)).tolist()
    return records


def load(folder):
    pins=json.loads((D.parent/"koruma/pins.json").read_text())
    batch=np.stack([np.stack(c.read(folder,s,pins))for s in c.STYLES])
    assert batch.shape==(3,5,PIXELS,3)
    assert np.array_equal(batch,batch.astype(np.uint8))
    x,p,q,n1,n3=batch.transpose(1,0,2,3).reshape(5,N,3)
    data=np.stack([coords(z.astype(np.int64))for z in (n3,n1,x,q)])
    return batch,data


def verify(doc,folder=None):
    assert doc["inputs"]==inputs() and doc["phase"]==0 and doc["tiles"]==96 and doc["pixels"]==N
    assert doc["scales"]==[B,M,H] and doc["floors"]==[14.03,1.94] and doc["order"]==list(ORDER)
    assert tuple(doc["levels"])==LEVELS
    if folder is not None:
        batch,data=load(folder)
        assert doc["comparison"]==compare(batch)
    for level,r in doc["levels"].items():
        assert r["certificate"]==certificate(level,r["numerators"],r["moments"])
        if folder is not None:assert r==compute(data,level,r["numerators"])
    ref={"sparsegrey":read("sparsegrey")["methods"],"chromagate":read("chromagate")["experiments"]}
    assert len(doc["comparison"])==10
    for k,r in doc["comparison"].items():
        label,name=k.split("/",1)
        old=ref[label][name]
        target=old["history" if label=="chromagate" else "attempts"][-1]
        assert target["passed"] and 0<=r["reduced"]<=N
        np.testing.assert_allclose(np.asarray(r["rows"])[:,[1,2,3,0]],target["measures"]["projected"],atol=1.e-9,rtol=0.)
        assert r["rms"]==np.sqrt(np.mean(np.square(r["rows"]),axis=0)).tolist()


def run(folder):
    hashes=inputs()
    batch,data=load(folder)
    levels={}
    for level in LEVELS:
        nums=solve(data,float(level))
        print(level,nums,flush=True)
        levels[level]=compute(data,level,nums)
        print(level,levels[level]["certificate"]["interval"],flush=True)
    doc=dict(inputs=hashes,phase=0,tiles=96,pixels=N,order=list(ORDER),floors=[14.03,1.94],
             scales=[B,M,H],levels=levels,comparison=compare(batch))
    verify(doc)
    return doc


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("data",nargs="?",type=Path)
    mode.add_argument("--check",type=Path,metavar="DATA")
    args=parser.parse_args()
    if args.data:OUT.write_text(json.dumps(run(args.data),indent=1,allow_nan=False)+"\n")
    data=read("rotbound")
    verify(data,args.check)
    for level,row in data["levels"].items():
        r=row["certificate"]
        print(level,r["interval"],float(F(r["gap_squared"])))
