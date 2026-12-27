"""Piksel başına serbest ortak kayma ve Q’ya teğet tek katsayı. FP64 eğitim tanısı."""
from pathlib import Path
import argparse
import json
import os
import sys

sys.dont_write_bytecode=True
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[k]="1"
import numpy as np
from scipy import optimize
import calibration
import greybox
import rgbprojection as rgb

D=Path(__file__).resolve().parent
OUT=D/"evidence/tangentbox.json"
LEVELS=("7.46","7.38")
N=32*108*108
PINS={
    "tangentfit.py":"e66c1194aa0734850eec94b059667f46ec0844e62ce3fce26a5248837c8c511e",
    "evidence/tangentfit.json":"c95dce6813910212e4a37197832dc602dc82b050c1f4c84270c5bb4127897bd0",
    "evidence/greybox.json":"5bc25bbb26f8bb050afe79637ff438f79a5685109c9d4e0ea19bf8e209b3a3aa",
}


def inputs():
    hashes={**calibration.sources(),**{k:calibration.digest(D/k)for k in (
        "tangentbox.py","test_tangentbox.py","greybox.py","cell.py","rgbprojection.py",*PINS)}}
    for k,h in PINS.items():assert hashes[k]==h,k
    return hashes


def axis(q):
    # Üç kanalın toplamı sıfır. Gri Q için ikinci koordinat sabit sıfır.
    r,g,b=q.T.astype(float)
    raw=np.stack((g-b,np.zeros_like(g),r-g))
    u=3.*raw-raw.sum(0)
    factor=np.sqrt((u*u).mean(0))
    return np.divide(u,factor,out=np.zeros_like(u),where=factor>0.)


def edges(c,lo,hi):
    # g + c_i h = d. Diğer iki kanal bu kenardaki h aralığını belirler.
    grey=np.all(c==0.,axis=0)
    for i in range(3):
        for d in (lo[i],hi[i]):
            a=np.full_like(d,-np.inf)
            b=np.full_like(d,np.inf)
            a[grey]=b[grey]=0.
            for j in range(3):
                if i==j:continue
                slope=c[j]-c[i]
                nz=slope!=0.
                below=np.divide(lo[j]-d,slope,out=np.zeros_like(d),where=nz)
                above=np.divide(hi[j]-d,slope,out=np.zeros_like(d),where=nz)
                a=np.where(nz,np.maximum(a,np.minimum(below,above)),a)
                b=np.where(nz,np.minimum(b,np.maximum(below,above)),b)
                a[(~nz)&((d<lo[j])|(d>hi[j]))]=np.inf
            ok=a<=b+1.e-12
            assert np.isfinite(a[ok]).all() and np.isfinite(b[ok]).all()
            yield i,d,a,b,ok


def project(u,v,c,lo,hi,sides):
    # Nokta içeride değilse altı olası kenar parçasının en yakınını bul.
    g=u.copy()
    h=np.where(np.all(c==0.,axis=0),0.,v)
    outside=np.zeros(len(u),bool)
    for i in range(3):
        diff=g+c[i]*h
        outside|=(diff<lo[i])|(diff>hi[i])
    best=np.full_like(g,np.inf)
    for i,d,a,b,ok in sides:
        j=np.flatnonzero(outside&ok)
        z=c[i,j]
        y=np.clip((v[j]+z*(d[j]-u[j]))/(1.+z*z),a[j],b[j])
        x=d[j]-z*y
        cost=(x-u[j])**2+(y-v[j])**2
        pick=cost<best[j]
        keep=j[pick]
        g[keep]=x[pick]
        h[keep]=y[pick]
        best[keep]=cost[pick]
    assert np.isfinite(best[outside]).all()
    return g,h


def problem(q,diff):
    c=axis(q)
    lo,hi=(255.*z.T for z in rgb.bounds(q/255.))
    u=diff.mean(2)
    v=(diff*c.T).mean(2)
    cost=np.mean(diff*diff,axis=(1,2))
    return c,lo,hi,list(edges(c,lo,hi)),u,v,cost


def solve(problem,level,fixed=None):
    c,lo,hi,sides,u,v,cost=problem
    limits=np.square([level,14.03])+np.array([-2.e-9,2.e-9])
    def calc(lam,result=False):
        a,b=lam
        k=1.+a-b
        assert k>0
        pu=(u[0]+a*u[1]-b*u[2])/k
        pv=(v[0]+a*v[1]-b*v[2])/k
        g,h=project(pu,pv,c,lo,hi,sides)
        power=(g@g+h@h)/len(g)
        rms2=cost+power-(2./len(g))*(u@g+v@h)
        if result:return g,h,pu,pv,np.sqrt(np.r_[rms2,power])
        return rms2[1:]-limits
    if fixed is not None:return fixed,calc(fixed,True)
    r=optimize.root(calc,[1.4,.7]if level>7.4 else [2.,1.],tol=1.e-10)
    assert np.min(r.x)>0. and max(abs(r.fun))<1.e-9,r
    return r.x.tolist(),calc(r.x,True)


def support_gap(g,h,u,v,c,sides):
    # Karesel uzaklığın birinci dereceden alt tahminini çokgenin her köşesinde sınar.
    x,y=2.*(g-u),2.*(h-v)
    loss=np.zeros_like(g)
    visited=np.zeros_like(g,dtype=bool)
    for i,d,a,b,ok in sides:
        visited|=ok
        slope=y-x*c[i]
        t=np.where(ok,np.where(slope<0.,b,a),0.)
        val=x*(g-d)+y*h-slope*t
        loss=np.where(ok,np.maximum(loss,val),loss)
    assert visited.all()
    return loss


def scores(d,targets):
    def rms(t):return float(np.sqrt(np.mean(t*t)))
    return [rms(d-z)for z in targets]+[rms(d)]


def check(level,lam,styles):
    a,b=lam
    k=1.+a-b
    assert min(lam)>=0. and k>0.
    assert tuple(styles)==calibration.STYLES
    for rec in styles.values():
        assert rec["pixels"]==N and 0<=rec["grey"]<=N and 0<=rec["at_box"]<=N
        assert 0.<=rec["box_error"]<1.e-9 and 0.<=rec["normal_error"]<1.e-8
        assert 0.<=rec["admit_error"]<1.e-9 and 0.<=rec["radial_loss"]<1.e-9
        assert 0.<=rec["linear_mean"]<=rec["linear_peak"]<1.e-7
    rms=np.sqrt(np.mean([np.square(r["rms"])for r in styles.values()],axis=0))
    obj,n1,x,q=np.square(rms)
    slack=np.array([level**2-n1,x-14.03**2,q-1.94**2])
    assert min(slack)>=0.
    correction=k*np.mean([r["linear_mean"]for r in styles.values()])
    lagrange=obj-a*slack[0]-b*slack[1]
    lower=lagrange-correction
    assert lower>0. and 0.<=obj-lower<1.e-7
    return dict(k=k,lambda_Q=0.,slack_squared=slack.tolist(),linear_correction=float(correction),
                lagrange=float(lagrange),lower=float(np.sqrt(lower)),gap_squared=float(obj-lower),
                rms=rms.tolist())


def measure(q,diff,p,level,fixed=None):
    from tangentfit import admit
    from cell import opp
    lam,(g,h,u,v,expected)=solve(p,level,fixed)
    c,lo,hi,sides=p[:4]
    residual=support_gap(g,h,u,v,c,sides)
    tangent=(c*h).T
    shift=tangent+g[:,None]
    np.testing.assert_allclose(scores(shift,diff),expected,rtol=0.,atol=1.e-10)
    styles={}
    for i,s in enumerate(calibration.STYLES):
        sl=slice(i*N,(i+1)*N)
        y=q[sl].astype(float)
        d=shift[sl]
        observed=255.*admit(y/255.,g[sl,None]/255.,tangent[sl]/255.)
        chroma=opp(y)
        dot=np.sum(chroma*opp(d),axis=1)
        loss=np.linalg.norm(chroma,axis=1)-np.linalg.norm(opp(y+d),axis=1)
        err=np.maximum(lo[:,sl].T-d,d-hi[:,sl].T)
        grey=np.all(chroma==0.,axis=1)
        assert not h[sl][grey].any()
        styles[s]=dict(pixels=N,rms=scores(d,diff[:,sl]),grey=int(grey.sum()),
                       at_box=int((err.max(1)>-1.e-10).sum()),
                       box_error=max(0.,float(err.max())),normal_error=float(abs(dot).max()),
                       radial_loss=max(0.,float(loss.max())),admit_error=float(abs(observed-d).max()),
                       linear_mean=float(residual[sl].mean()),linear_peak=float(residual[sl].max()))
    return dict(multipliers=lam,styles=styles,result=check(level,lam,styles))


def comparison(levels):
    old=json.loads((D/"evidence/tangentfit.json").read_text())
    grey=json.loads((D/"evidence/greybox.json").read_text())
    assert all(v["phase"]==0 and v["tiles"]==96 for v in (old,grey))
    out={}
    for key,series in old["experiments"].items():
        level=key.split("/")[1]
        best=levels[level]["result"]["rms"][0]
        hist=series["history"]
        first=hist[0]
        solution=first["solution"]
        assert solution["limits"]==[float(level),14.03,1.94]
        def pool(stage):
            values=np.sqrt(np.mean(np.square(first["measures"][stage]),axis=0))
            return values[[3,0,1,2]].tolist()
        raw,final=pool("raw"),pool("projected")
        assert final[2]<14.03 and not hist[-1]["passed"]
        g=grey["levels"][level]["certificate"]["rms"][0]
        assert g>best
        out[key]=dict(size=len(series["ids"]),pre_limit=solution["rms"],rounded_raw=raw,
                      projected=final,delta_pre=solution["rms"][0]-best,delta_projected=final[0]-best,
                      missing_X=14.03-final[2],prior_brightness=g,attempts=len(hist),
                      previous_error=hist[-1].get("error"))
    assert len(out)==8
    return out


def bank(folder):
    q,target=greybox.load(folder)
    assert q.shape==(N*3,3)
    return q,target,problem(q,target.astype(float))


def verify(doc,folder=None):
    assert doc["inputs"]==inputs() and doc["phase"]==0 and doc["tiles"]==96
    assert doc["pixels"]==N*3 and doc["strength"]==3. and doc["floors"]==[14.03,1.94]
    assert doc["order"]==["N3","N1","X","Q"] and tuple(doc["levels"])==LEVELS
    if folder is not None:args=bank(folder)
    for level,r in doc["levels"].items():
        assert r["result"]==check(float(level),r["multipliers"],r["styles"])
        if folder is not None:assert r==measure(*args,float(level),r["multipliers"])
    assert doc["comparison"]==comparison(doc["levels"])


def run(folder):
    pins=inputs()
    args=bank(folder)
    levels={}
    for level in LEVELS:
        levels[level]=measure(*args,float(level))
        print(level,levels[level]["result"],flush=True)
    doc=dict(inputs=pins,phase=0,tiles=96,pixels=3*N,strength=3.,floors=[14.03,1.94],
             order=["N3","N1","X","Q"],levels=levels,comparison=comparison(levels))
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
    data=json.loads(OUT.read_text())
    verify(data,args.check)
    for k,r in data["levels"].items():print(k,r["result"]["lower"],r["result"]["rms"])
