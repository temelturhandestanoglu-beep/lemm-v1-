"""R51 and R52. Training-only, target-screened S32 hint for the direct expert."""
from pathlib import Path
import numpy as np
import torch
from train import RAY,checkpoint,recover,record,write,digest
import fit2,scene2,radiance as r,spatial
from projection import features
from game.proof import codes,floats
PARENT=r.HERE/'models/r49.lnr'
TEACHER=r.ROOT/'models/s32.g2'

def safe(x,t,y):
    a,b=y-x,t-x
    aligned=(a*b).sum(-1)>0
    no_spill=((y>=0)&(y<=1)).all(-1)&((a*a).sum(-1)<=(b*b).sum(-1))
    closer=(y-t).abs().sum(-1)<b.abs().sum(-1)
    return aligned&no_spill&closer

@torch.no_grad()
def prepare():
    if digest(TEACHER.read_bytes())!='e968499c9ebba05a0369bda249920172aec5b7b23c62c700eec1131950ccc33b':
        raise ValueError('wrong training teacher')
    teacher=spatial.decode(TEACHER.read_bytes())
    rng=np.random.default_rng(391)
    rows,twins=[],[]
    for i,path in enumerate(scene2.verify('train',RAY/'train')):
        d=fit2.npz(path)
        s=slice(i%3,None,3)
        x,x0,t,t0=[d[k][s] for k in ('x','x0','t','t0')]
        if i%2:x,x0=floats(codes(x)),floats(codes(x0))
        q=r.tensor(x)
        u=features(q).permute(0,2,3,1).reshape(-1,27)
        z=features(r.tensor(x0)).permute(0,2,3,1).reshape(-1,27)
        y=teacher(q).permute(0,2,3,1).reshape(-1,3)
        t=torch.from_numpy(t.reshape(-1,3))
        keep=safe(u[:,:3],t,y)
        valid=~d['hud'][s]
        ids=np.stack([rng.choice(np.flatnonzero((d['material'][s]==j)&valid),512) for j in range(1,7)])
        rows.append(torch.cat([u,t,y,keep[:,None]],-1)[ids])
        const=valid&~d['changed'][s]&(np.max(np.abs(x-x0),axis=-1)<1e-6)
        const&=(np.max(np.abs(d['t'][s]-t0),axis=-1)<1e-6)
        idx=np.flatnonzero(const)
        delta=(u[idx,6:12]-z[idx,6:12]).abs().amax(1).numpy()>.0001
        if delta.any():
            use=rng.choice(idx[delta],512)
            twins.append(torch.stack([u[use],z[use]],1))
    return torch.cat(rows,1),torch.cat(twins)

def fit(data,twins,name,steps=1200):
    bound={'r51':6,'r52':12}[name]
    cfg=dict(steps=steps,seed=391,parent=digest(PARENT.read_bytes()),teacher=digest(TEACHER.read_bytes()),
             columns=bound,source=digest(Path(__file__).read_bytes()),
             data=[digest(a.numpy().tobytes()) for a in (data,twins)],
             safe_n=data[:,:,-1].sum(1).tolist(),group_n=data.size(1),twin_n=len(twins))
    out=r.WORK/'factor'/name
    out.mkdir(parents=True,exist_ok=True)
    net=r.load(PARENT)
    h=net.direct
    opt=torch.optim.Adam(h.parameters(),lr=.0006)
    torch.manual_seed(391)
    start=0
    curve=[]
    if (out/'resume.json').exists():
        state=recover(out,cfg)
        start=state['step']
        net.load_state_dict(state['model'])
        opt.load_state_dict(state['optimizer'])
        torch.set_rng_state(state['torch'])
        curve=state['log']
    for i in range(start+1,steps+1):
        if i==901:opt.param_groups[0]['lr']=.00012
        ids=torch.randint(data.size(1),(6,192))
        a,b=twins[torch.randint(len(twins),(384,))].unbind(1)
        f,t,y,k=data[torch.arange(6)[:,None],ids].reshape(-1,34).split([27,3,3,1],-1)
        opt.zero_grad()
        d,da,db=h.predict(torch.cat([f,a,b]))[2].split([len(f),len(a),len(b)])
        pred=f[:,:3]+d
        mae=(pred-t).abs().mean()
        # Keep the physical target everywhere. A correct hint that already
        # loses to the prediction must not pull that prediction backwards.
        excess=((pred-t).abs().mean(1,keepdim=True)-(y-t).abs().mean(1,keepdim=True)).relu()
        hint=(k*excess).sum()/k.sum().clamp(min=1)
        trace=(da-db).abs().mean()
        loss=mae+.7*hint+2.*trace+.15*(pred-pred.clamp(0,1)).abs().mean()
        if not loss.isfinite():raise ValueError('loss')
        loss.backward()
        opt.step()
        with torch.no_grad():
            h.a.weight[:,bound:].zero_()
            for p in h.parameters():p.clamp_(-7.95,7.95)
        if i in (1,100,400,800,steps):
            curve.append(dict(step=i,mae=mae.item(),regret=hint.item(),trace=trace.item()))
        if i%400==0 or i==steps:
            checkpoint(out,dict(config=cfg,model=net.state_dict(),optimizer=opt.state_dict(),
                                torch=torch.get_rng_state(),log=curve,step=i))
    raw=r.encode(net)
    write(out/'model.lnr',raw)
    record(out/'result.json',dict(config=cfg,sha256=digest(raw),curve=curve))
    print(name,digest(raw),curve[-1],flush=True)

if __name__=='__main__':
    import client
    with client.exclusive(timeout=600):
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        data=prepare()
        for key in ('r51','r52'):fit(*data,key)
