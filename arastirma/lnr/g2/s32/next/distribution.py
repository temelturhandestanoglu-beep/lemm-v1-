"""Full context chromaticity distribution. No history, scene IDs or renderer inputs."""
from pathlib import Path
import json,torch,numpy as np
from torch.nn import functional as F
import train,retrain
from train import digest,write,record
from contextnet import Context,stencil
import radiance as r

def features(x):
    return stencil(torch.from_numpy(x).permute(0,3,1,2),9).permute(0,2,3,1)

def bank():
    path=r.WORK/'distribution.pt'
    sig=path.with_suffix('.json')
    key=[digest((r.HERE/p).read_bytes()) for p in ['contextnet.py','distribution.py','train.py','retrain.py','field/probe.py','field/stage.py']]
    if sig.is_file():
        s=json.loads(sig.read_bytes())
        if s['key']==key and digest(path.read_bytes())==s['digest']:return torch.load(path,weights_only=True)
    retrain.extraction=features
    b=retrain.prepare()
    tmp=path.with_suffix('.tmp')
    torch.save(b,tmp)
    tmp.replace(path)
    record(sig,dict(key=key,digest=digest(path.read_bytes())))
    return b

def study(bank,v,seed=391,steps=2200,stop=None,trace=.5,recipe='ramp',drop='',tag=None):
    home=r.WORK/(tag or f'd{v}-{seed}')
    home.mkdir(exist_ok=True,parents=True)
    data,twins,dev=bank
    cfg=dict(v=v,seed=seed,steps=steps,trace=trace,recipe=recipe,drop=drop,data=train.fingerprint(bank),
             code=[digest((r.HERE/p).read_bytes()) for p in ['contextnet.py','train.py','distribution.py']])
    rng=np.random.default_rng(seed)
    torch.manual_seed(seed)
    m=Context(v)
    opt=torch.optim.Adam(m.parameters(),lr=.002)
    initial=[p.detach().clone() for p in m.parameters()]
    start=0
    log=[]
    if (home/'resume.json').exists():
        ck=train.recover(home,cfg)
        m.load_state_dict(ck['model'])
        opt.load_state_dict(ck['optimizer'])
        rng.bit_generator.state=ck['rng']
        torch.set_rng_state(ck['torch'])
        start=ck['step']
        log=ck['log']
    # Equal material draws, separate exposure axes, and a fixed number of random draws.
    pools=[[np.flatnonzero(g[2].numpy()==k) for k in range(1,7)] for g in data]
    weights=(256,768,128,0,256,640)
    for i in range(start+1,(stop or steps)+1):
        if i in (steps*2//3,steps*9//10):
            for p in opt.param_groups:p['lr']*=.4
        batch=[]
        for n,row,groups in zip(weights,data,pools):
            if not n:continue
            each=n//12
            ids=np.concatenate([rng.choice(j,each) for j in groups]+[rng.integers(len(row[0]),size=n-6*each)])
            batch.append([a[ids] for a in row])
        f,t,mat=map(torch.cat,zip(*batch))
        ix=rng.integers(len(twins[0]),size=256)
        a,b=[u[ix] for u in twins]
        opt.zero_grad()
        h,z,d=m.predict(torch.cat((f,a,b)))
        y=f[:,:3]+d[:len(f)]
        e=y-t
        l=(e*e.new_tensor(r.REC)).sum(1,keepdim=True)
        c=e-l
        both=(d[-512:-256]-d[-256:]).abs().mean()
        clip=(y-y.clamp(0,1)).abs().mean()
        robust=(e.square()+1e-6).sqrt().mean()
        # Auxiliary training-only classifier. Inference sees the same hidden activations.
        labels=torch.repeat_interleave(torch.tensor([0,1,2,2,0]),torch.tensor([256,768,128,256,640]))
        aux=F.cross_entropy(z[:len(f),:3]*4,labels)
        scale=min(1,max(0,(i-400)/600)) if recipe=='ramp' else 1
        losses={'data':robust,'luma':l.abs().mean()*.15,'color':c.abs().mean()*.16,
            'clip':clip*.15,'trace':both*scale*trace,'transport':aux*.015}
        loss=sum(v for k,v in losses.items() if k!=drop)
        loss.backward()
        opt.step()
        if i in (1,100,400,800,1200,1800,2200,3000,4000,steps):
            row=dict(step=i,dev=train.validation(m,dev),loss={k:float(a.detach()) for k,a in losses.items()})
            log.append(row)
            print(home.name,i,[round(q[0],6) for q in row['dev'].values()],flush=True)
            write(home/f'step{i}.lnr',r.encode(m))
        if i%400==0 or i in (stop,steps):
            train.checkpoint(home,dict(step=i,config=cfg,model=m.state_dict(),optimizer=opt.state_dict(),
                           rng=rng.bit_generator.state,torch=torch.get_rng_state(),log=log))
    if stop and stop<steps:return
    cast=retrain.cast(m,bank)
    raw=r.encode(m)
    write(home/'model.lnr',raw)
    record(home/'result.json',dict(config=cfg,curve=log,sha256=digest(raw),cast=cast,
             changed=[int((a!=b).sum()) for a,b in zip(initial,m.parameters())]))
    return m

if __name__=='__main__':
    b=bank()
    for version in [9,10,11]:
        study(b,version)
