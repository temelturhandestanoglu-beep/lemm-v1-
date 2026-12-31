"""Test material balance and nearest-neighbor detail with matched object-free pairs."""
import torch,numpy as np
from distribution import bank
from train import digest,fingerprint,record,write
import radiance as r

def fit(data,variant,seed=391,steps=1800):
    groups,twins,dev=data
    parent=r.HERE/'models/r17.lnr'
    out=r.WORK/(variant+'-'+str(seed))
    out.mkdir(exist_ok=True)
    torch.manual_seed(seed)
    rng=np.random.default_rng(seed)
    m=r.load(parent)
    model=m.direct
    opt=torch.optim.Adam(model.parameters(),lr=.001)
    masks=[[np.flatnonzero(g[2].numpy()==k) for k in range(1,7)] for g in groups]
    log=[]
    # Texture can separate materials with similar local RGB. Preserve twin invariance.
    bound={'r18':6,'r19':12,'r20':12,'r21':24}[variant]
    for i in range(1,steps+1):
        if i==1300:
            for g in opt.param_groups:g['lr']=.0003
        rows=[]
        for k in [0,5]:
            j=np.concatenate([rng.choice(mask,count) for mask,count in zip(masks[k],[64,64,64,128,224,64])])
            rows.append([a[j] for a in groups[k][:3]])
        x,t,mat=map(torch.cat,zip(*rows))
        idx=rng.integers(len(twins[0]),size=256)
        z=torch.cat((x,twins[0][idx],twins[1][idx]))
        opt.zero_grad()
        d=model.predict(z)[-1]
        y=x[:,:3]+d[:len(x)]
        e=y-t
        l=(e*e.new_tensor(r.REC)).sum(1,keepdim=True)
        robust=(e.square()+1.e-6).sqrt().mean()
        pair=(d[-512:-256]-d[-256:]).abs().mean()
        clip=(y-y.clamp(0,1)).abs().mean()
        loss=robust+.13*l.abs().mean()+.12*(e-l).abs().mean()+.18*clip+pair*(1. if variant=='r20' else 5.)
        loss.backward()
        opt.step()
        with torch.no_grad():model.a.weight[:,bound:].zero_()
        if i in (1,400,800,1200,1800):
            with torch.no_grad():
                rows=[]
                for name,f,t,mat in dev:
                    if name!='ray':continue
                    d=model.predict(f)[2]
                    mae=(f[:,:3]+d-t).abs().mean(-1)
                    rows.append([float(mae.mean())]+[float(mae[mat==k].mean()) for k in range(1,7)])
                score=np.mean(rows,0).tolist()
                row=dict(step=i,held_dev_direct=score,pair=float(pair),robust=float(robust),clip=float(clip))
                log.append(row)
                print(variant,i,np.round(score,5),float(pair),flush=True)
    raw=r.encode(m)
    write(out/'model.lnr',raw)
    record(out/'result.json',dict(seed=seed,variant=variant,steps=steps,groups=[64,64,64,128,224,64],
           columns=bound,data=fingerprint(data),curve=log,parent=digest(parent.read_bytes()),sha256=digest(raw)))
if __name__=='__main__':
    data=bank()
    for key in ('r18','r19','r20','r21'):fit(data,key)
