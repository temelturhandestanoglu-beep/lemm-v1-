"""Frozen meter sensitivity. Development frames only. No model or dataset writes."""
from pathlib import Path
import sys,gzip,json
import numpy as np
import torch
import radiance,photometry,fit2,scene2,learn32,identity
from field import stage

def sources():
    root=radiance.ROOT/".work"
    for p in scene2.verify("dev",root/"scene2/.work/dev"):
        yield "ray2",p.stem,fit2.npz(p),7
    for p in learn32.paths(root/"s32-probe/light/data","dev"):
        yield "light32",p.stem,fit2.npz(p),1
    for i in range(8):
        yield "field",str(i),stage.sequence("dev",i),9

def gates(net,q):
    z=q.reshape(-1,1024,3)
    l=(z*z.new_tensor(radiance.REC)).sum(-1,keepdim=True)
    logits=net.measure.meter(net.measure.proj(torch.cat((z,(z-l)/(.06+l)),-1)).relu()).squeeze(-1)
    def togate(v):
        return (.5+v).clamp(0,1).reshape(q.shape[0],q.shape[1]).numpy()
    base=net.measure(z).squeeze(-1)
    result={"original":togate(base)}
    if abs(logits.mean(-1)-base).max()>2e-5:raise ValueError("vote mismatch")
    for c in (1,2,4,8,16,32):
        result["clip"+str(c)]=togate(logits.clamp(-c,c).mean(-1))
    ordered=logits.sort(-1).values
    for k in (32,64,128):
        result["trim"+str(k)]=togate(ordered[:,k:1024-k].mean(-1))
    for n in (4,8):
        v=logits.reshape(-1,n,32//n,n,32//n).mean((2,4)).reshape(-1,n*n)
        result["tiles"+str(n)]=togate(v.median(1).values)
    return result

def inputs(d,object_id):
    x=photometry.tensor_grid(radiance.tensor(d["x"]))
    x0=photometry.tensor_grid(radiance.tensor(d["x0"]))
    a=(d["id"]==object_id)&~d["hud"]
    mask=photometry.tensor_grid(radiance.tensor(np.repeat(a[...,None],3,axis=-1).astype("f")))[...,:1]>0
    w=x.new_tensor(radiance.REC)
    lum=(x*w).sum(-1,keepdim=True)
    values=[x,x0,torch.where(mask,lum,x)]
    for col in torch.eye(3):
        for sign in (-1,1):
            c=(col-(col*w).sum())*sign
            scale=torch.minimum((1-lum)/c.max(),-lum/c.min())*.98
            v=torch.where(mask,lum+c*scale,x)
            if ((v*w).sum(-1,keepdim=True)-lum).abs().max()>1e-6 or v.min()<0 or v.max()>1:
                raise ValueError("isoluminance")
            values.append(v)
    return torch.stack(values),mask.any(1).numpy().ravel()

@torch.no_grad()
def run(path):
    torch.set_num_threads(1)
    net=radiance.load(path)
    rows={}
    for domain,name,d,body in sources():
        q,valid=inputs(d,body)
        ans=rows.setdefault(domain,{}).setdefault(name,{})
        for meth,pred in gates(net,q).items():
            expected=int(domain=="ray2")
            delta=np.ptp(pred[2:],axis=0)[valid]
            ans[meth]=dict(n=len(delta),error=float(abs(pred[0]-expected).mean()),
                twin=float(abs(pred[0]-pred[1]).mean()),swing=float(delta.mean()),
                p95=float(np.percentile(delta,95)),peak=float(delta.max()),
                flip=float(((pred[2:].min(0)<.5)&(pred[2:].max(0)>=.5))[valid].mean()))
    result={}
    for domain,data in rows.items():
        result[domain]={meth:{metric:float(np.mean([rec[meth][metric] for rec in data.values()]))
                                  for metric in next(iter(data.values()))[meth]}
                        for meth in next(iter(data.values()))}
        print(domain)
        for k,v in result[domain].items():
            print(k,*[round(v[a],5) for a in ("error","twin","swing","p95","flip")])
    return dict(model=identity.sha(path),test=identity.sha(__file__),rows=rows,summary=result)

if __name__=="__main__":
    result=run(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("xb") as f:
        f.write(gzip.compress(identity.encode(result),mtime=0))
