"""Paired appearance statistics. R and its repeat are evaluator inputs only."""
import hashlib
import types
import numpy as np
from game import proof
import silver32 as old

NONE,UNKNOWN,PASS,FAIL=old.NONE,old.UNKNOWN,old.PASS,old.FAIL
GROUPS=("all","static","moving")
CONTROLS=("X","S32","G32")
SIGNALS=("fp32","srgb8")
PINS={"models/s32.g2":"e968499c9ebba05a0369bda249920172aec5b7b23c62c700eec1131950ccc33b",
      "s32/models/g32.g2":"6d1486568826a21e54b4f2e0cd16f349b11158f278bf8927685f654833756afe",
      "s32/identity.py":"db1c5a09f918876edae85122dd90b3865ad0a0cfbd861d09930697535804303e",
      "s32/silver32.py":"2e24d61e86d5b49fe141b5e30f26525da31db74886b7721e3b8969a8d43f6d49",
      "measure2.py":"41d41a3b94a0203d399b553c1eab3cc9c138022b18cad0c5e131b086d6c7d51a",
      "../tools/metrics.py":"37aa50a7ecf369b88785a47eae3b67a20893aeac1a388e376c2c0d979b7906c9",
      "../tools/reference.py":"c87168d44032356422d3640b624cba1731ce52900d6d32064e1b9f16b500c991",
      "game/proof.py":"ab6e0891b0e0de26727ca7cfd3fb3c3266ac966cc1ede7120eb5dc3ba3dee34f"}


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def check_pins():
    for name,expected in PINS.items():
        require(old.sha(old.ROOT/name)==expected,"frozen dependency changed")


def frozen():
    key="../tools/metrics.py"
    data=(old.ROOT/key).read_bytes()
    require(hashlib.sha256(data).hexdigest()==PINS[key],"A1 metrics changed")
    mod=types.ModuleType("_look_a1")
    exec(compile(data,key,"exec"),mod.__dict__)
    return mod


def legacy(path):
    # Read the two pinned old networks without importing the Linux-only resource module.
    import torch
    from torch.nn import functional as F
    import identity
    data=path.read_bytes()
    info=identity.parse(data)
    require(info["sha256"]==PINS[path.relative_to(old.ROOT).as_posix()],"wrong baseline")
    w=info["width"]
    weights=torch.from_numpy(np.frombuffer(data[20:],"<f4").copy())
    dims=[(w,3,3,3),(w,),(w,w,3,3),(w,),(3,w,1,1),(3,)]
    params=[a.reshape(shape) for a,shape in zip(weights.split([int(np.prod(s)) for s in dims]),dims)]
    @torch.no_grad()
    def run(x):
        y=np.empty_like(x)
        h,b=x.shape[1:3]
        for j in range(0,h,256):
            for i in range(0,b,256):
                top,left=max(0,j-2),max(0,i-2)
                tile=x[:,top:j+258,left:i+258]
                src=torch.from_numpy(tile.copy()).permute(0,3,1,2)
                a=src
                for n in (0,2):
                    a=F.conv2d(F.pad(a,(1,1,1,1),mode="replicate"),*params[n:n+2]).relu()
                out=(src+F.conv2d(a,*params[4:])).clamp(0,1).permute(0,2,3,1).numpy()
                y[:,j:j+256,i:i+256]=out[:,j-top:j-top+256,i-left:i-left+256]
        return y
    return run


def inference(model):
    import torch
    import radiance
    torch.set_num_threads(1)
    net=radiance.load(model)
    net.eval()
    @torch.no_grad()
    def run(x):
        out=radiance.infer(net,x.copy())
        require(isinstance(out,np.ndarray) and out.shape==x.shape and out.dtype==np.float32
                and np.isfinite(out).all() and out.min()>=0 and out.max()<=1,"new model output")
        return out
    return {"S32":legacy(old.ROOT/"models/s32.g2"),"G32":legacy(old.ROOT/"s32/models/g32.g2"),"Y":run}


def reduce_group(parts):
    # As in A1, sum strong-effect inner products before taking nonlinear ratios.
    n=sum(q["n"] for q in parts)
    result={"n":n}
    for key in ("effect_n","protect_n","shadow_n","target_norm2"):
        result[key]=sum(p[key] for p in parts)
    for key in (*old.DISTANCES,"protect"):
        den=key+"_n" if key in ("shadow","protect") else "n"
        values=(key,"x_"+key) if key!="protect" else (key,)
        for k in values:
            result[k]=(sum(row[k]*row[den] for row in parts if row[den])/result[den]
                       if result[den] else None)
    u,w=(sum(row["target_norm2"]*row[key] for row in parts if row["target_norm2"])
         for key in ("energy","gain"))
    v=result["target_norm2"]
    result.update(gain=w/v if v else None,energy=u/v if v else None,
                  cos=w/(u*v)**.5 if u*v else None,
                  orthogonal=(max(u-w*w/v,0)/(3*result["effect_n"]))**.5 if v else None)
    return result


def artifact(active,mv,raw,y,previous):
    """Protection diagnostics versus X on independently marked defects. No R as a target."""
    x=raw[0]
    diff=y[0]-x
    support=int(active.sum())
    dx=np.diff(diff,axis=1)
    dy=np.diff(diff,axis=0)
    a=active[:,1:]&active[:,:-1]
    b=active[1:]&active[:-1]
    row=dict(n=support,change=float(abs(diff[active]).sum(dtype=float)),
             edges=int(a.sum()+b.sum()),gradient=float(abs(dx[a]).sum(dtype=float)+abs(dy[b]).sum(dtype=float)),
             temporal=0.,matches=0)
    if previous is not None and support:
        prev,mask=previous
        h,w=active.shape
        j,i=np.where(active)
        flow=mv[j,i]
        u,v=i+flow[:,0],j+flow[:,1]
        ok=(u>=0)&(v>=0)&(u<=w-1)&(v<=h-1)
        u,v=u[ok],v[ok]
        xx,yy=u.astype(int),v.astype(int)
        right,down=np.minimum(xx+1,w-1),np.minimum(yy+1,h-1)
        fx,fy=(u-xx)[:,None],(v-yy)[:,None]
        valid=(mask[yy,xx]&mask[yy,right]&mask[down,xx]&mask[down,right])
        warp=(prev[yy,xx]*(1-fx)+prev[yy,right]*fx)*(1-fy)+(prev[down,xx]*(1-fx)+prev[down,right]*fx)*fy
        row.update(matches=int(valid.sum()),temporal=float(abs(diff[j[ok],i[ok]]-warp)[valid].sum(dtype=float)))
    return row,(diff,active)


def measure(data,meta,runners,signal):
    metrics=frozen()
    require(signal in SIGNALS,"unknown transfer")
    transform=(lambda x:proof.floats(proof.codes(x))) if signal=="srgb8" else (lambda x:x)
    review=meta.get("inspection")
    names=(*GROUPS,"clean","defect") if review else GROUPS
    parts={key:{g:[] for g in names} for key in (*runners,"R2")}
    coverage=0
    defects=[]
    previous=None
    tolerance=0.
    for i,record in enumerate(meta["timeline"]):
        k=slice(i,i+1)
        raw=data["x"][k]
        x=transform(raw)
        tolerance=max(tolerance,float(np.max(abs(x-raw))))
        if record["phase"]!="steady":
            previous=None
            continue
        active=(data["valid"][k]==1)&(data["hud"][k]==0)
        moving=np.hypot(data["mv"][k,...,0],data["mv"][k,...,1])>np.float32(.05)
        masks=dict(all=active,static=active&~moving,moving=active&moving)
        if review:
            flagged=np.zeros_like(active)
            for frame,l,t,w,h in review["defect_boxes"]:
                if frame==i:
                    flagged[:,t:t+h,l:l+w]=True
            masks.update(clean=active&~flagged,defect=active&flagged)
        coverage+=int(active.sum())
        r=transform(data["r"][k])
        base=metrics._detail(metrics._luma(x))
        for key in parts:
            y=transform(data["repeat"][k] if key=="R2" else runners[key](x))
            values={}
            metrics._appearance(values,"r",x,y,r,masks,metrics._detail(metrics._luma(y)),base)
            for group in masks:
                prefix="r_"+group+"_"
                parts[key][group].append({k[len(prefix):]:v for k,v in values.items() if k.startswith(prefix)})
            if key=="Y" and review:
                row,previous=artifact(masks["defect"][0],data["mv"][i],x,y,previous)
                defects.append(row)
    require(coverage>0,"no valid steady pixels")
    grouped={k:{g:reduce_group(parts[k][g]) for g in names} for k in parts}
    region=None
    if defects:
        region={}
        for key,den in (("change","n"),("gradient","edges"),("temporal","matches")):
            n=sum(q[den] for q in defects)
            region[den]=n
            region[key]=sum(q[key] for q in defects)/(3*n) if n else None
    return dict(groups=grouped,valid=coverage,max_input_rounding=tolerance,defect_protection=region)


def pairwise(rows,group,control):
    samples=[]
    for index,row in enumerate(rows):
        g=row["groups"]
        if group not in g["Y"]:
            continue
        y=g["Y"][group]
        if y["n"]<64:
            continue
        x=y["x_mae"] if control=="X" else g[control][group]["mae"]
        samples.append((index,x-y["mae"],g["R2"][group]["mae"],x,y["mae"]))
    stats=old.aggregate_stats
    report=dict(status=UNKNOWN,support=len(samples),baseline=stats([q[3] for q in samples]),
                Y=stats([q[4] for q in samples]),benefit=stats([q[1] for q in samples]),
                noise=stats([q[2] for q in samples]),
                benefit_plus_noise=stats([q[1]+q[2] for q in samples]),
                benefit_minus_noise=stats([q[1]-q[2] for q in samples]))
    if not samples:
        return report
    worst=min(samples,key=lambda x:x[1])
    report.update(worst=worst[0],worst_gain=worst[1])
    if len(samples)>=8 and len(samples)==len(rows):
        if report["benefit_plus_noise"]["ci"][1]<0 or any(q[1]+q[2]<-.001 for q in samples):
            report["status"]=FAIL
        elif (report["benefit"]["ci"][0]>max(.0001,report["noise"]["mean"])
              and report["benefit_minus_noise"]["ci"][0]>0
              and all(q[1]-q[2]>=-.001 for q in samples)):
            report["status"]=PASS
    return report


def merge(flags):
    flags=list(flags)
    return NONE if not flags else FAIL if FAIL in flags else PASS if set(flags)=={PASS} else UNKNOWN


def summarize(rows,eligible):
    if not rows:
        return dict(closer=NONE,appearance=NONE)
    controls={key:{g:pairwise(rows,g,key) for g in (*GROUPS,"clean")} for key in CONTROLS}
    closer=merge(controls[key][group]["status"] for group in GROUPS for key in CONTROLS)
    evidence=[]
    for record in rows:
        row={}
        for name,key in (("r","Y"),("repeat","R2")):
            for group in ("static","moving"):
                for metric,value in record["groups"][key][group].items():
                    row[name+"_"+group+"_"+metric]=value
        evidence.append(row)
    full=old.decide(evidence)
    appearance=full["status"]
    # The old gate compares paired gains minus repeat noise. Also apply the new
    # requirement that the *lower* gain bound exceed the measured repeat floor.
    for g in ("static","moving"):
        info=controls["X"][g]
        if appearance==PASS and info["benefit"]["ci"][0]<=info["noise"]["mean"]:
            appearance=UNKNOWN
    if not eligible:
        closer=UNKNOWN if closer==PASS else closer
        appearance=UNKNOWN if appearance==PASS else appearance
    return dict(closer=closer,appearance=appearance,paired=controls,thresholds=full["groups"],
                eligible_for_pass=eligible)
