"""Matched minimax material fine-tuning on the two train illuminations for LNG3 v14."""
from pathlib import Path
import torch
import numpy as np
import train,retrain,radiance as r
from projection import features
from train import digest,record,write,checkpoint,recover

def draw_data():
    rng=np.random.default_rng(391)
    rows=[]
    # No evaluation file is opened by the trainer. Save only compact balanced samples.
    for i,p in enumerate(train.scene2.verify('train',train.RAY/'train')):
        for d in (train.fit2.npz(p),retrain.lighting(i)):
            j=int(rng.integers(0,2))
            take=np.arange(j,len(d['x']),2)
            x=d['x'][take]
            z=d['material'][take]
            t=d['t'][take]
            ok=~d['hud'][take]
            if i%2:x=train.floats(train.codes(x))
            f=features(r.tensor(x)).permute(0,2,3,1)
            ids=np.stack([rng.choice(np.flatnonzero((z==k)&ok),768) for k in range(1,7)])
            rows.append(torch.cat((f.reshape(-1,27)[ids],r.tensor(t).permute(0,2,3,1).reshape(-1,3)[ids]),-1))
    return torch.cat(rows,1).contiguous()

def fit(data,out,name,steps=1600,seed=391,stop=None):
    parent=r.HERE/'models/r42.lnr'
    tag={'r43':False,'r44':True}[name]
    cfg=dict(name=name,version=14,robust=tag,steps=steps,seed=seed,parent=digest(parent.read_bytes()),
             data=digest(data.numpy().tobytes()),source=[digest((r.HERE/p).read_bytes()) for p in
              ('balance.py','projection.py','contextnet.py','train.py','radiance.py','retrain.py')])
    start=0
    curve=[]
    out.mkdir(parents=True,exist_ok=True)
    teacher=r.load(parent).direct.requires_grad_(False)
    net=r.load(parent)
    head=net.direct
    if head.a.weight[:,6:].count_nonzero():raise ValueError('point expert expected')
    opt=torch.optim.Adam(head.parameters(),lr=.00065)
    torch.manual_seed(seed)
    if (out/'resume.json').is_file():
        ck=recover(out,cfg)
        net.load_state_dict(ck['model'])
        opt.load_state_dict(ck['optimizer'])
        torch.set_rng_state(ck['torch'])
        start=ck['step']
        curve=ck['log']
    # Both losses share the sample stream. Compare group deviations to a frozen
    # baseline on the *same* pixels. Targets are always rendered radiance.
    for i in range(start+1,(stop or steps)+1):
        if i==3*steps//4:opt.param_groups[0]['lr']*=.25
        f,t=data[torch.arange(6)[:,None],torch.randint(data.size(1),(6,192))].split([27,3],-1)
        opt.zero_grad()
        old=teacher.predict(f)[2]
        y=f[...,:3]+head.predict(f)[2]
        err=(y-t).abs().mean((1,2))
        ref=(f[...,:3]+old-t).abs().mean((1,2))
        ratio=(err-ref)/ref.clamp(min=.01)
        regret=(ratio*10).logsumexp(0)/10
        delta=(y-y.clamp(0,1)).abs().mean()
        loss=err.mean()+.12*delta+(.025 if tag else 0)*regret
        if not loss.isfinite():raise ValueError('invalid loss')
        loss.backward()
        opt.step()
        with torch.no_grad():
            head.a.weight[:,6:].zero_()
            for p in head.parameters():p.clamp_(-7.95,7.95)
        if i in (1,100,400,800,1200,steps):
            curve.append(dict(step=i,loss=loss.item(),train=err.detach().tolist(),reference=ref.tolist()))
        if i%400==0 or i in (steps,stop):
            checkpoint(out,dict(config=cfg,step=i,model=net.state_dict(),optimizer=opt.state_dict(),
                                log=curve,torch=torch.get_rng_state()))
    if stop and stop<steps:return
    raw=r.encode(net)
    write(out/'model.lnr',raw)
    record(out/'result.json',dict(config=cfg,curve=curve,sha256=digest(raw)))
    print(name,digest(raw),flush=True)
if __name__=='__main__':
    import client
    with client.exclusive(300):
        out=r.WORK/'projection'
        data=draw_data()
        for key in ('r43','r44'):fit(data,out/key,key)
