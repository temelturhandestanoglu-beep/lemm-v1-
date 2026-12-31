"""R49/R50. Learn an exposure margin robust to replacements in a 32x32 sample."""
import torch
import numpy as np
from pathlib import Path
from domain.fit import synth
from chroma.fit import gather
from game.proof import codes,floats
import radiance as r
from train import record,digest,write,checkpoint,recover

def datasets():
    a=np.stack([synth(i+391000) for i in range(384)])
    retro=torch.from_numpy(np.concatenate((a,floats(codes(a)),floats((a*255+.5).astype('u1')))))
    return [g[...,:6].contiguous() for g in gather()]+[retro.view(-1,1024,3).repeat(1,1,2)]

def adverse(response,sign,n):
    # Exact minimizer for n substitutions from the finite palette.
    z=response*sign[:,None]
    value=z[:,:1024].mean(1)
    if not n:return value
    bad=z[:,1024:].amin(1)
    excess=(z[:,:1024].topk(n,dim=1).values-bad[:,None]).relu()
    return value-excess.sum(1)/1024.

def fit(data,name,steps=1200):
    parent=r.HERE/'models/r42.lnr'
    net=r.load(parent)
    dest=r.WORK/'factor'/name
    dest.mkdir(parents=True,exist_ok=True)
    n={'r49':0,'r50':40}[name]
    cfg=dict(steps=steps,seed=391,replace=n,parent=digest(parent.read_bytes()),
             source=digest(Path(__file__).read_bytes()),data=[digest(g.numpy().tobytes()) for g in data])
    torch.manual_seed(cfg['seed'])
    h=net.measure
    opt=torch.optim.Adam(h.parameters(),lr=.004)
    sign=torch.where(torch.arange(24)<10,1.,-1.).repeat(2)
    palette=torch.cartesian_prod(*([torch.tensor([0.,.015,.06,.18,.5,1.])]*3))
    start=0
    curve=[]
    if (dest/'resume.json').exists():
        ck=recover(dest,cfg)
        net.load_state_dict(ck['model'])
        opt.load_state_dict(ck['optimizer'])
        torch.set_rng_state(ck['torch'])
        start=ck['step']
        curve=ck['log']
    for step in range(start+1,steps+1):
        if step==901:opt.param_groups[0]['lr']=.001
        v=torch.cat([g[torch.randint(len(g),(nrow,))] for g,nrow in zip(data,(10,6,4,4))])
        rgb=torch.cat([torch.cat(v.split(3,-1)),palette.expand(48,-1,-1)],1)
        l=(rgb*rgb.new_tensor(r.REC)).sum(-1,keepdim=True)
        opt.zero_grad()
        q=torch.cat((rgb,(rgb-l)/(.06+l)),-1)
        response=h.meter(h.proj(q).relu()).squeeze(-1)
        z=adverse(response,sign,n)
        risk=(.75-z).relu()
        worst=risk.topk(6).values.mean()
        spread=(response[:,:1024].mean(1).reshape(2,-1).diff(dim=0)).abs().mean()
        loss=risk.mean()+.20*worst+.08*spread
        if not loss.isfinite():raise ValueError('bad loss')
        loss.backward()
        torch.nn.utils.clip_grad_norm_(h.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        with torch.no_grad():
            for p in h.parameters():p.clamp_(-7.95,7.95)
        if step in (1,100,400,800,steps):
            curve.append(dict(step=step,risk=risk.mean().item(),tail=worst.item(),spread=spread.item()))
        if step%400==0 or step==steps:
            checkpoint(dest,dict(config=cfg,model=net.state_dict(),optimizer=opt.state_dict(),
                                 step=step,torch=torch.get_rng_state(),log=curve))
    raw=r.encode(net)
    write(dest/'model.lnr',raw)
    record(dest/'result.json',dict(config=cfg,sha256=digest(raw),curve=curve))
    print(name,digest(raw),curve[-1],flush=True)

if __name__=='__main__':
    import client
    with client.exclusive(timeout=600):
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        data=datasets()
        for name in ('r49','r50'):fit(data,name)
