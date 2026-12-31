"""Train only the R17 photometric meter with equal-luminance object interventions."""
from pathlib import Path
import sys
import numpy as np
import torch
from torch.nn import functional as F
import fit2,scene2,learn32,retrain,photometry,radiance as r
from train import RAY,LIGHT
from field import stage,probe
from identity import sha,digest,atomic
from game.proof import codes,floats

STEPS=1600
PARENT=r.HERE/"models/r17.lnr"
PIN="db229ea04f367f0a36c6ace9084771f88ab2f4969d32c4a533a33a46c42d2684"


def pack(d,idnum):
    x=d["x"]
    x0=d.get("x0",x)
    mask=((d["id"]==idnum)&~d["hud"]) if idnum else np.zeros(x.shape[:-1],bool)
    def sample(a):return photometry.tensor_grid(r.tensor(a))
    m=sample(np.repeat(mask[...,None],3,axis=-1).astype("f"))[...,:1]
    raw=torch.cat((sample(x),sample(x0),m),-1)
    screen=torch.cat((sample(floats(codes(x))),sample(floats(codes(x0))),m),-1)
    return torch.cat((raw,screen),0)


def gather():
    a=[]
    for i,path in enumerate(scene2.verify("train",RAY/"train")):
        a.extend([pack(fit2.npz(path),7),pack(retrain.lighting(i),7)])
    b=[pack(fit2.npz(path),1) for path in learn32.paths(LIGHT,"train")]
    c=[pack(stage.sequence("train",i),9) for i in range(8)]
    c.extend(pack(probe.pair("train",i,k),0) for i in range(8) for k in probe.KINDS)
    return [torch.cat(values) for values in (a,b,c)]


def rotate(draw):
    x=draw[...,:3]
    x0=draw[...,3:6]
    mask=draw[...,6:7]>.5
    w=x.new_tensor(r.REC)
    lum=(x*w).sum(-1,keepdim=True)
    q=[x,x0,torch.where(mask,lum,x)]
    for col in torch.eye(3):
        for sign in (-1,1):
            c=sign*(col-(col*w).sum())
            scale=.98*torch.minimum((1-lum)/c.max(),-lum/c.min())
            q.append(torch.where(mask,lum+scale*c,x))
    return torch.stack(q,1)


def frozen(net):
    return digest(torch.nn.utils.parameters_to_vector([*net.direct.parameters(),
                         *net.film.parameters()]).detach().numpy().tobytes())


def train(name,data,root):
    if name not in ("r26","r27") or sha(PARENT)!=PIN:
        raise ValueError("trial or parent")
    out=root/name
    out.mkdir(parents=True,exist_ok=False)
    net=r.load(PARENT)
    before=frozen(net)
    for p in net.parameters():p.requires_grad_(False)
    for p in net.measure.parameters():p.requires_grad_(True)
    torch.manual_seed(391)
    opt=torch.optim.Adam(net.measure.parameters(),lr=.003)
    target=(torch.arange(24)<10)[:,None].float().expand(-1,9)
    rows=torch.arange(24)[:,None]
    cfg=dict(name=name,parent=PIN,train=[digest(g.numpy().tobytes()) for g in data],
             seed=391,steps=STEPS,lr=.003,logit=.07,gate=.32 if name=="r27" else 0.,
             script=sha(__file__),experts=before,domain_batch=[10,9,5],pixels=256)
    order,curve=[],[]
    for i in range(1,STEPS+1):
        if i==1201:opt.param_groups[0]["lr"]=.00075
        frames=[torch.randint(len(g),(n,)) for g,n in zip(data,cfg["domain_batch"])]
        ix=torch.randint(1024,(24,256))
        order.append(digest(torch.cat(frames).numpy().tobytes()+ix.numpy().tobytes()))
        draw=torch.cat([g[f] for g,f in zip(data,frames)])[rows,ix]
        samples=rotate(draw)
        opt.zero_grad()
        z=net.measure(samples.reshape(-1,256,3)).view(24,9)
        ce=F.binary_cross_entropy_with_logits(z/.35,target)
        twin=((z-z[:,1:2]).square()+1e-6).sqrt().mean()
        gate=(.5+z).clamp(0,1)
        worst=(gate.amax(1)-gate.amin(1)).mean()
        loss=ce+cfg["logit"]*twin+cfg["gate"]*worst
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.measure.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        with torch.no_grad():
            for p in net.measure.parameters():p.clamp_(-7.95,7.95)
        if i==1 or i%100==0:
            curve.append(dict(step=i,loss=loss.item(),ce=ce.item(),twin=twin.item(),worst=worst.item()))
        if i%400==0:
            print(name,curve[-1],flush=True)
            torch.save(dict(config=cfg,meter=net.measure.state_dict(),opt=opt.state_dict(),step=i,
                       order=order,torch=torch.get_rng_state(),curve=curve),out/"next.pt")
            (out/"next.pt").replace(out/"last.pt")
    buf=r.encode(net)
    path=out/"model.lnr"
    path.write_bytes(buf)
    loaded=r.load(path)
    if sha(path)==PIN or before!=frozen(loaded) or r.encode(loaded)!=buf:
        raise ValueError("not meter-only training")
    result=dict(config=cfg,sha=sha(path),order=digest("".join(order).encode()),
                checkpoint=sha(out/"last.pt"),curve=curve)
    atomic(out/"result.json",result)
    print(name,result["sha"],result["order"][:12],flush=True)
    return result


def fit(root):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data=gather()
    rows=[train(k,data,root) for k in ("r26","r27")]
    if rows[0]["order"]!=rows[1]["order"]:raise ValueError("unmatched sample order")


if __name__=="__main__":fit(Path(sys.argv[1]))
