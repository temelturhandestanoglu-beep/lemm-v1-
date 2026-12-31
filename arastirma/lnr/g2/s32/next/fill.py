"""Train the active film branch with paired fill-light interventions, holding the meter fixed."""
from pathlib import Path
import numpy as np
import torch
import radiance as r
from train import record,checkpoint,recover,write,digest
from distribution import bank
from field import stage
from projection import features
from game.proof import codes,floats

@torch.no_grad()
def panel():
    rng=np.random.default_rng(391)
    rows=[]
    for i in range(8):
        for k in (0,5,10,16,18,21):
            d=stage.frame('train',i,k,('fill','radiosity','highlight','contact'))
            # Different target lighting at fixed camera and albedo. One chart per actual X.
            x=d['x'][None]
            if (i+k)%2:x=floats(codes(x))
            f=features(r.tensor(x)).permute(0,2,3,1).reshape(-1,27)
            t=torch.from_numpy(d['t'].reshape(-1,3))
            same=torch.from_numpy((np.abs(d['t']-d['x']).max(-1)<.0001).reshape(-1))
            lit=(t-f[:,:3]).mean(1)>.005
            for keep in (lit,~lit):
                idx=np.flatnonzero(keep)
                if not idx.size:continue
                p=rng.choice(idx,1024)
                rows.append(torch.cat((f[p],t[p],same[p,None].float()),1))
    return torch.cat(rows)

def fit(d,priors,name,steps=1200):
    seed=391
    weight={'r47':0.,'r48':.75}[name]
    dest=r.WORK/'projection'/name
    dest.mkdir(parents=True,exist_ok=True)
    p=r.HERE/'models/r42.lnr'
    cfg=dict(seed=seed,steps=steps,weight=weight,parent=digest(p.read_bytes()),
             source=digest(Path(__file__).read_bytes()),data=[digest(x.numpy().tobytes()) for x in (d,*priors)])
    m=r.load(p)
    h=m.film
    teacher=r.load(p).film.requires_grad_(False)
    if h.a.weight[:,6:].count_nonzero():raise ValueError('point branch required')
    opt=torch.optim.Adam(h.parameters(),lr=.00025)
    start=0
    curve=[]
    torch.manual_seed(seed)
    if (dest/'resume.json').exists():
        ck=recover(dest,cfg)
        m.load_state_dict(ck['model'])
        opt.load_state_dict(ck['optimizer'])
        start=ck['step']
        torch.set_rng_state(ck['torch'])
        curve=ck['log']
    for i in range(start+1,steps+1):
        if i==900:opt.param_groups[0]['lr']=.00006
        opt.zero_grad()
        f,t,flat=d[torch.randint(len(d),(768,))].split([27,3,1],1)
        a,b=[q[torch.randint(len(q),(384,))] for q in priors]
        z=torch.cat((a,b))
        c=h.predict(f)[2]
        u=h.predict(z[:,:27])[2]
        prior=teacher.predict(z[:,:27])[2]
        err=f[:,:3]+c-t
        y=z[:,:3]+u
        control=(u-prior).abs().mean()
        main=(y-z[:,27:]).abs().mean()
        protect=(flat*c.abs()).sum()/(3*flat.sum().clamp(min=1))
        # Directional loss also sees weak and dark radiance. No global alpha scaling.
        lum=(err*err.new_tensor(r.REC)).sum(-1)
        terms=[main,control,err.abs().mean(),lum.abs().mean(),protect]
        loss=sum(k*v for k,v in zip((1.,.32,.85,.25,weight),terms))
        if not loss.isfinite():raise ValueError('invalid radiance')
        loss.backward()
        opt.step()
        with torch.no_grad():
            h.a.weight[:,6:].zero_()
            for item in h.parameters():item.clamp_(-7.95,7.95)
        if i in (1,100,400,800,steps):curve.append([i]+[v.item() for v in terms])
        if i%400==0:checkpoint(dest,dict(config=cfg,step=i,model=m.state_dict(),optimizer=opt.state_dict(),
                                         torch=torch.get_rng_state(),log=curve))
    raw=r.encode(m)
    write(dest/'model.lnr',raw)
    record(dest/'result.json',dict(config=cfg,sha256=digest(raw),curve=curve))
    print(name,digest(raw),curve[-1],flush=True)
if __name__=='__main__':
    import client
    with client.exclusive(600):
        d=panel()
        groups=bank()[0]
        anchors=[torch.cat(groups[i][:2],1) for i in (1,4)]
        for name in ('r47','r48'):fit(d,anchors,name)
