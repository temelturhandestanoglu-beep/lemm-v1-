"""Single robust meter fitted once and transferred between frozen expert pairs."""
from pathlib import Path
import sys
import numpy as np
import torch
import torch.nn.functional as F
from game.proof import codes,floats
from identity import sha,digest,atomic
from .fit import r,legacy,PARENTS,synth,STEPS


def gather():
    data=legacy.gather()
    a=np.stack([synth(i+391000) for i in range(768)])
    b=floats((a*255+.5).astype("u1"))
    x=torch.from_numpy(np.concatenate((a,floats(codes(a)),b)).reshape(-1,1024,3))
    return data+[torch.cat((x,x,x[...,:1]*0),dim=-1)]


def augment(draw):
    x=draw[...,:3]
    twin=draw[...,3:6]
    mask=draw[...,6:7]>.5
    n=len(x)
    w=x.new_tensor(r.REC)
    l=(x*w).sum(-1,keepdim=True)
    col=torch.eye(3)[torch.randint(3,(n,1))]
    c=(col-(col*w).sum(-1,keepdim=True))*(2*torch.randint(2,(n,1,1))-1)
    scale=.98*torch.minimum((1-l)/c.amax(-1,keepdim=True),-l/c.amin(-1,keepdim=True))
    equal=torch.where(mask,l+scale*c,x)
    patch=torch.where(torch.rand(n,x.size(1),1)<torch.rand(n,1,1)*.16,
                      torch.rand(n,1,3).square(),twin)
    return torch.stack((x,twin,equal,patch))


def fit(root):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data=gather()
    out=root/"joint"
    out.mkdir(parents=True,exist_ok=False)
    parent,pin=PARENTS["r32"]
    path=r.HERE/"models"/(parent+".lnr")
    if sha(path)!=pin:raise ValueError("parent")
    meter=r.load(path).measure
    torch.manual_seed(391)
    opt=torch.optim.Adam(meter.parameters(),lr=.004)
    sign=torch.where(torch.arange(32)<14,1.,-1.)
    weight=torch.where(torch.arange(32)<26,1.,.18)
    rows=torch.arange(32)[:,None]
    cfg=dict(parent=pin,train=[digest(g.numpy().tobytes()) for g in data],
        seed=391,steps=STEPS,lr=.004,script=sha(__file__),legacy=sha(legacy.__file__),
        domain_batch=[14,8,4,6],pixels=192)
    order,curve=[],[]
    for i in range(1,STEPS+1):
        if i==1801:opt.param_groups[0]["lr"]=.001
        frames=[torch.randint(len(g),(n,)) for g,n in zip(data,cfg["domain_batch"])]
        ix=torch.randint(1024,(32,192))
        draw=torch.cat([g[f] for g,f in zip(data,frames)])[rows,ix]
        samples=augment(draw)
        order.append(digest(torch.cat(frames).numpy().tobytes()+ix.numpy().tobytes()+torch.get_rng_state().numpy().tobytes()))
        opt.zero_grad()
        z=meter(samples.reshape(-1,192,3)).reshape(4,32)
        ce=(F.softplus(-3*z*sign)*weight).mean()
        drift=(z[:,:26]-z[1:2,:26]).abs().mean()
        gate=(z[:,:26]+.5).clamp(0,1)
        swing=(gate.amax(0)-gate.amin(0)).mean()
        loss=ce+.29*drift+.15*swing
        loss.backward()
        torch.nn.utils.clip_grad_norm_(meter.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        with torch.no_grad():
            for p in meter.parameters():p.clamp_(-7.95,7.95)
        if i==1 or i%100==0:
            curve.append(dict(step=i,loss=loss.item(),ce=ce.item(),drift=drift.item(),swing=swing.item()))
        if i%600==0:
            print(curve[-1],flush=True)
            torch.save(dict(config=cfg,meter=meter.state_dict(),opt=opt.state_dict(),step=i,
                order=order,torch=torch.get_rng_state(),curve=curve),out/"next.pt")
            (out/"next.pt").replace(out/"last.pt")
    atomic(out/"result.json",dict(config=cfg,order=digest("".join(order).encode()),
                checkpoint=sha(out/"last.pt"),curve=curve))
    for name,(parent,pin) in zip(("r33","r34"),PARENTS.values()):
        dst=root/name
        dst.mkdir(parents=True,exist_ok=False)
        path=r.HERE/"models"/(parent+".lnr")
        if sha(path)!=pin:raise ValueError("parent")
        model=r.load(path)
        before=legacy.frozen(model)
        model.measure.load_state_dict(meter.state_dict())
        buf=r.encode(model)
        path=dst/"model.lnr"
        path.write_bytes(buf)
        loaded=r.load(path)
        if sha(path)==pin or before!=legacy.frozen(loaded) or r.encode(loaded)!=buf:
            raise ValueError("not meter-only training")
        result=dict(parent=pin,experts=before,training=sha(out/"result.json"),sha=sha(path))
        atomic(dst/"result.json",result)
        print(name,result["sha"],flush=True)


if __name__=="__main__":fit(Path(sys.argv[1]))
