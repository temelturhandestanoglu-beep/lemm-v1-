"""Continue R32 with retro-output retention and matched recoloring."""
from pathlib import Path
import sys
import torch
import torch.nn.functional as F
from identity import sha,digest,atomic
from .fit import r,legacy,PARENTS
from .joint import gather
from . import joint

PIN="17cc9d6403b074038a033d3ef31c1ec14463b03c3e38dff28eea243ed02cc063"
STEPS=1800


def augment(draw):
    x,t=draw[...,:3],draw[...,3:6]
    mask=draw[...,6:7]>.5
    n=len(x)
    w=x.new_tensor(r.REC)
    l=(x*w).sum(-1,keepdim=True)
    col=torch.eye(3)[torch.randint(3,(2,n,1))]
    c=(col-(col*w).sum(-1,keepdim=True))*(2*torch.randint(2,(2,n,1,1))-1)
    scale=.98*torch.minimum((1-l)/c.amax(-1,keepdim=True),-l/c.amin(-1,keepdim=True))
    equal=torch.where(mask,l+scale*c,x)
    return torch.cat((torch.stack((x,t)),equal))


def fit(root,teacher):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    if sha(teacher)!=PIN:raise ValueError("wrong teacher")
    data=gather()
    out=root/"retain"
    out.mkdir(parents=True,exist_ok=False)
    original=r.load(teacher).measure.requires_grad_(False)
    meter=r.load(teacher).measure
    torch.manual_seed(391)
    opt=torch.optim.Adam(meter.parameters(),lr=.002)
    sign=torch.where(torch.arange(24)<14,1.,-1.)
    rows=torch.arange(36)[:,None]
    cfg=dict(parent=PIN,train=[digest(g.numpy().tobytes()) for g in data],
        seed=391,steps=STEPS,lr=.002,script=sha(__file__),legacy=sha(legacy.__file__),
        source=sha(joint.__file__),domain_batch=[14,6,4,12],pixels=224)
    order,curve=[],[]
    for i in range(1,STEPS+1):
        if i==1351:opt.param_groups[0]["lr"]=.0005
        frames=[torch.randint(len(g),(n,)) for g,n in zip(data,cfg["domain_batch"])]
        ix=torch.randint(1024,(36,224))
        draw=torch.cat([g[f] for g,f in zip(data,frames)])[rows,ix]
        samples=augment(draw[:24])
        retro=draw[24:,:,:3]
        order.append(digest(torch.cat(frames).numpy().tobytes()+ix.numpy().tobytes()+torch.get_rng_state().numpy().tobytes()))
        opt.zero_grad()
        z=meter(samples.reshape(-1,224,3)).reshape(4,24)
        k=meter(retro)
        ce=F.softplus(-3*z*sign).mean()
        keep=F.softplus(3*k).mean()+.24*(k-original(retro)).abs().mean()
        gate=(z+.5).clamp(0,1)
        swing=(gate.amax(0)-gate.amin(0)).mean()
        loss=ce+.50*keep+.17*swing+.07*(z-z[1:2]).abs().mean()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(meter.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        with torch.no_grad():
            for p in meter.parameters():p.clamp_(-7.95,7.95)
        if i==1 or i%100==0:
            curve.append(dict(step=i,loss=loss.item(),ce=ce.item(),keep=keep.item(),swing=swing.item()))
        if i%600==0:
            print(curve[-1],flush=True)
            torch.save(dict(config=cfg,meter=meter.state_dict(),opt=opt.state_dict(),step=i,
                order=order,torch=torch.get_rng_state(),curve=curve),out/"next.pt")
            (out/"next.pt").replace(out/"last.pt")
    atomic(out/"result.json",dict(config=cfg,order=digest("".join(order).encode()),
                checkpoint=sha(out/"last.pt"),curve=curve))
    for name,(parent,pin) in zip(("r35","r36"),PARENTS.values()):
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
        if sha(path)==pin or sha(path)==PIN or before!=legacy.frozen(loaded) or r.encode(loaded)!=buf:
            raise ValueError("not meter-only training")
        result=dict(parent=pin,experts=before,training=sha(out/"result.json"),sha=sha(path))
        atomic(dst/"result.json",result)
        print(name,result["sha"],flush=True)


if __name__=="__main__":fit(Path(sys.argv[1]),Path(sys.argv[2]))
