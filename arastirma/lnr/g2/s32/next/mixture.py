"""Fit the exposure decision to rendered error, with counterfactual object removal."""
import numpy as np
import torch
from torch.nn import functional as F
from domain.fit import synth
from train import RAY,LIGHT,record,write,digest,checkpoint,recover
import radiance as r,scene2,learn32,fit2,retrain
from field import stage
from photometry import tensor_grid
from game.proof import codes,floats
from projection import features
PARENT=r.HERE/'models/r42.lnr'

@torch.no_grad()
def render(d,index,m):
    # Draws are fixed before optimization. Transfer X through the actual sRGB8 path in half.
    idx=np.arange(index%3,len(d['x']),3)
    x,x0,t=[d[k][idx] for k in ('x','x0','t')]
    if index%2:x,x0=floats(codes(x)),floats(codes(x0))
    valid=~d['hud'][idx]
    q=r.tensor(x)
    f=features(q).permute(0,2,3,1)
    a,b=[part.predict(f)[-1] for part in (m.direct,m.film)]
    gt=torch.from_numpy(t)
    count=torch.from_numpy(valid.sum((1,2))).clamp(min=1)
    # A scalar per frame interpolates two radiometric predictions before clipping.
    losses=[]
    for gate in torch.linspace(0.,1.,9):
        y=(f[...,:3]+b+gate*(a-b)).clamp(0,1)
        e=(y-gt).abs().mean(-1)
        losses.append((e*torch.from_numpy(valid)).sum((1,2))/count)
    curve=torch.stack(losses,-1)
    return tensor_grid(q),tensor_grid(r.tensor(x0)),curve

def examples():
    m=r.load(PARENT)
    blocks=[]
    files=scene2.verify('train',RAY/'train')
    for domain,ds in enumerate(((fit2.npz(p) for p in files),(retrain.lighting(i) for i in range(len(files))),
                (fit2.npz(p) for p in learn32.paths(LIGHT,'train')),(stage.sequence('train',i) for i in range(8)))):
        rows=[render(d,i,m) for i,d in enumerate(ds)]
        blocks.append([torch.cat(k) for k in zip(*rows)])
    raw=np.stack([synth(i+391000) for i in range(384)]).reshape(-1,1024,3)
    retro=torch.from_numpy(np.concatenate((raw,floats(codes(raw)),floats((raw*255+.5).astype('u1')))))
    # No photometric labels on these scenes. Keep the previous decision as an anchor.
    with torch.no_grad():anchor=m.measure(retro).clamp(-.5,.5)
    return blocks,retro,anchor

def fit(data,name,steps=1600,seed=391):
    blocks,retro,anchor=data
    net=r.load(PARENT)
    weight={'r45':0.,'r46':.25}[name]
    dest=r.WORK/'projection'/name
    dest.mkdir(parents=True,exist_ok=True)
    cfg=dict(name=name,seed=seed,steps=steps,parent=digest(PARENT.read_bytes()),twin=weight,
             source=digest(open(__file__,'rb').read()),data=[digest(a.numpy().tobytes()) for a in
                    (retro,anchor,*(q for block in blocks for q in block))])
    opt=torch.optim.Adam(net.measure.parameters(),lr=.004)
    start=0
    log=[]
    torch.manual_seed(seed)
    if (dest/'resume.json').exists():
        ck=recover(dest,cfg)
        net.load_state_dict(ck['model'])
        opt.load_state_dict(ck['optimizer'])
        torch.set_rng_state(ck['torch'])
        start=ck['step']
        log=ck['log']
    for step in range(start+1,steps+1):
        if step==1201:opt.param_groups[0]['lr']=.0008
        groups=[]
        for block in blocks:
            ids=torch.randint(len(block[0]),(8,))
            groups.append([a[ids] for a in block])
        x,z,curve=map(torch.cat,zip(*groups))
        j=torch.randint(len(retro),(16,))
        a=torch.cat((x,z,retro[j]))
        samples=torch.randint(1024,(80,256))
        samples[32:64]=samples[:32]
        opt.zero_grad()
        y=net.measure(a[torch.arange(80)[:,None],samples]).view(-1)
        u,v,b=y.split([32,32,16])
        target=curve.argmin(-1)/8
        # Mean absolute regret at the two endpoints with a minimum weight for ties.
        benefit=(curve[:,0]-curve[:,-1]).abs().clamp(.002,.06)
        risk=(F.binary_cross_entropy_with_logits(2*u,target,reduction='none')*benefit).mean()/.025
        twin=(u-v).abs().mean()
        distil=F.smooth_l1_loss(b.clamp(-.5,.5),anchor[j,0])
        loss=risk+weight*twin+.8*distil
        if not loss.isfinite():raise ValueError('loss')
        loss.backward()
        opt.step()
        with torch.no_grad():
            for p in net.measure.parameters():p.clamp_(-7.95,7.95)
        if step in (1,100,400,800,1200,steps):
            log.append(dict(step=step,risk=risk.item(),twin=twin.item(),distil=distil.item()))
        if step%400==0 or step==steps:
            checkpoint(dest,dict(config=cfg,model=net.state_dict(),step=step,optimizer=opt.state_dict(),
                                 torch=torch.get_rng_state(),log=log))
    raw=r.encode(net)
    write(dest/'model.lnr',raw)
    record(dest/'result.json',dict(config=cfg,sha256=digest(raw),log=log))
    print(name,digest(raw),flush=True)
if __name__=='__main__':
    import client
    with client.exclusive(timeout=600):
        data=examples()
        for key in ('r45','r46'):fit(data,key)
