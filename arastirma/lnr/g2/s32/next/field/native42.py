"""One full C++ R42 invocation per registered native development frame."""
from pathlib import Path
import hashlib,sys,subprocess
import numpy as np
import torch
from field import stage,probe
import client,radiance,identity,spatial
from identity import read,sha,digest,atomic

PIN="073bdf069e338602ce8484b0ce1a785618dfbeef95a72cad7fe28f8a59ab403e"
W=(1920,2560)
N=256
REF=Path(stage.__file__).parent/"native"


def render(i,w):
    ref=REF/f"native-{i}-{w}.json"
    info=read(ref)
    spec=probe.recipe("dev",i)
    if info["code"]!={Path(m.__file__).name:sha(m.__file__) for m in (stage,probe)} or spec!=info["spec"]:
        raise ValueError("wrong producer")
    expected=info["result"]
    h=w*9//16
    x=np.empty((h,w,3),'f')
    t=np.empty_like(x)
    mat=np.empty((h,w),'u1')
    hashes={k:hashlib.sha256() for k in ("x","t","x0","t0","id")}
    cursor=0
    for j,d in stage.native("dev",i,w,rows=16,k=0):
        if j!=cursor:raise ValueError("missing row")
        cursor+=len(d["x"])
        x[j:cursor],t[j:cursor],mat[j:cursor]=d["x"],d["t"],d["material"]
        for k,q in hashes.items():q.update(d[k].tobytes())
    computed={k:q.hexdigest() for k,q in hashes.items()}
    if cursor!=h or computed!=expected["sha"] or (w,h)!=(expected["width"],expected["height"]):
        raise ValueError("reference mismatch")
    return x,t,mat,dict(index=i,family=spec["family"],width=w,height=h,reference=sha(ref),sha=computed)


def scores(v,t,mat):
    if v.shape!=t.shape or not np.isfinite(v).all() or v.min()<0 or v.max()>1:
        raise ValueError("invalid inference")
    err=np.abs(v-t).mean(-1,dtype=np.float64).ravel()
    n=np.bincount(mat.ravel(),minlength=7)
    if n.min()<64 or n.size!=7:raise ValueError("material coverage")
    part=np.bincount(mat.ravel(),weights=err,minlength=7)/n
    return dict(all=float(err.mean()),balanced=float(part[1:].mean()),material=part.tolist())


def delta(y,x):
    return {k:np.subtract(y[k],x[k]).tolist() for k in x}


def patches(x,yy,xx):
    # Crop real image boundaries separately so both layers replicate their own borders.
    h,w=x.shape[:2]
    if yy.min()<2 or xx.min()<2 or yy.max()>h-3 or xx.max()>w-3:
        raise ValueError("interior points only")
    d=np.arange(-2,3)
    return x[yy[:,None,None]+d[None,:,None],xx[:,None,None]+d[None,None,:]]


def subsample(x,t,y,mat,i,w,baselines):
    rng=np.random.default_rng([391,i,w])
    h=mat.shape[0]
    points=np.concatenate([rng.choice(np.flatnonzero(mat[2:-2,2:-2]==m),N,replace=False)
                           for m in range(7)])
    a,b=np.divmod(points,w-4)
    yy,xx=a+2,b+2
    pix=yy,xx
    p=patches(x,yy,xx)
    rows={k:scores(v[pix],t[pix],mat[pix]) for k,v in (("X",x),("R42",y))}
    for k,m in baselines.items():
        v=spatial.predict(m,p)[:,2,2]
        rows[k]=scores(v,t[pix],mat[pix])
    return dict(n_per_class=N,indices=digest((yy*w+xx).astype("<i8").tobytes()),scores=rows,
                paired={k:delta(rows["R42"],v) for k,v in rows.items() if k!="R42"})


def measure(i,w,bin_dir,baselines):
    x,t,mat,info=render(i,w)
    print("verified",i,w,flush=True)
    expected=read(REF/f"native-{i}-{w}.json")["result"]
    counts=np.bincount(mat.ravel()).tolist()
    raw=scores(x,t,mat)
    if counts!=expected["counts"] or sum(counts)!=expected["n"] or any(
            not np.allclose(v,expected[k],rtol=0,atol=1e-12) for k,v in raw.items()):
        raise ValueError("input mismatch")
    cmd=[bin_dir/"cpu",bin_dir/"weights.lnr",str(w),str(len(x))]
    out=subprocess.run(cmd,input=x.tobytes(),stdout=subprocess.PIPE,check=True).stdout
    y=np.frombuffer(out,'<f4').reshape(x.shape)
    pred=scores(y,t,mat)
    sample=subsample(x,t,y,mat,i,w,baselines)
    return dict(**info,counts=counts,output=digest(out),X=raw,R42=pred,
                paired=delta(pred,raw),sample=sample)


def run(folder):
    torch.set_num_threads(1)
    model=radiance.HERE/"models"/"r42.lnr"
    if sha(model)!=PIN:raise ValueError("model pin")
    bin_dir,receipt=client.audit(model)
    paths={k:identity.candidate(k)[1] for k in ("s32","g32")}
    baseline={k:spatial.decode(p.read_bytes()) for k,p in paths.items()}
    setup=dict(model=PIN,script=sha(__file__),cpu=receipt["files"]["cpu"],
               package=receipt["package"],controls={k:sha(p) for k,p in paths.items()},
               scope="dev",k=0,precision="linear FP32",seed=391,labels=["occluder",*probe.MATERIALS])
    folder.mkdir(parents=True,exist_ok=True)
    for i in range(8):
        for w in W:
            dest=folder/f"frame-{i}-{w}.json"
            if dest.exists():
                r=read(dest)
                if r["setup"]!=setup or r["result"]["reference"]!=sha(REF/f"native-{i}-{w}.json"):
                    raise ValueError("stale record")
                continue
            row=measure(i,w,bin_dir,baseline)
            atomic(dest,dict(setup=setup,result=row))
            print("scored",i,w,row["X"]["all"],row["R42"]["all"],flush=True)
    if client.audit(model)[1]!=receipt:raise ValueError("changed binary")


if __name__=="__main__":run(Path(sys.argv[1]))
