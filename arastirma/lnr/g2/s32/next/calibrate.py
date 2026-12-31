"""Reduce sensitivity to object removal with paired, exposure-diverse meter training."""
import torch,numpy as np
from torch.nn import functional as F
import radiance as r
from photometry import Meter,tensor_grid
from train import RAY,LIGHT,write,record,digest
from game.proof import codes,floats
from field import probe,stage
import fit2,retrain,scene2,learn32

def gathered():
    def tensor(x):return tensor_grid(r.tensor(x))
    def samples(d):
        x,y=d['x'],d.get('x0',d['x'])
        return torch.stack([tensor(a) for a in (x,y,floats(codes(x)),floats(codes(y)))],1)
    a=[]
    for i,p in enumerate(scene2.verify('train',RAY/'train')):
        a.extend([samples(fit2.npz(p)),samples(retrain.lighting(i))])
    b=[samples(fit2.npz(p)) for p in learn32.paths(LIGHT,'train')]
    c=[samples(stage.sequence('train',i)) for i in range(8)]
    c.extend(samples(probe.pair('train',i,k)) for i in range(8) for k in ('cue','hidden','decoy'))
    return [torch.cat(g) for g in (a,b,c)]

def fit(train,seed=391,steps=2400):
    root=r.WORK/f'calibration-{seed}'
    root.mkdir(exist_ok=True)
    parent=r.HERE/'models/r15.lnr'
    m=r.load(parent)
    torch.manual_seed(seed)
    meter=Meter()
    opt=torch.optim.Adam(meter.parameters(),lr=.009)
    ys=(torch.arange(32)<14)[:,None].float()
    log=[]
    for i in range(1,steps+1):
        opt.zero_grad()
        draw=torch.cat([a[torch.randint(len(a),(n,))] for a,n in zip(train,[14,12,6])])
        ix=torch.randint(1024,(32,256))
        j=torch.arange(32)[:,None]
        # Activation and bulk RGB values at corresponding points on two renders.
        a=draw[j,torch.randint(2,(32,1))*2,ix]
        b=draw[j,torch.randint(2,(32,1))*2+1,ix]
        z=meter(torch.cat([a,b]))
        err=F.binary_cross_entropy_with_logits(z,ys.repeat(2,1))
        logits=z[:32]-z[32:]
        robust=(logits.square()+.01).sqrt().mean()
        loss=err+.05*robust
        loss.backward()
        opt.step()
        with torch.no_grad():
            for p in meter.parameters():p.clamp_(-7.95,7.95)
        if i in (400,1200,steps):
            row=dict(step=i,ce=float(err.detach()),delta=float(robust.detach()))
            log.append(row)
            print(seed,row,flush=True)
    m.measure.load_state_dict(meter.state_dict())
    with torch.no_grad():
        m.measure.meter.weight.mul_(.35)
        m.measure.meter.bias.mul_(.35)
    raw=r.encode(m)
    write(root/'model.lnr',raw)
    record(root/'result.json',dict(seed=seed,steps=steps,log=log,sha256=digest(raw),
             input=[digest(a.numpy().tobytes()) for a in train],parent=digest(parent.read_bytes())))
    return m

if __name__=='__main__':
    data=gathered()
    for seed in (391,947,2027):fit(data,seed)
