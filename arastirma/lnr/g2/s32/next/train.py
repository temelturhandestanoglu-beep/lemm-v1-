"""Matched full-context training. Checkpointing includes draw order and both RNGs."""
import json,hashlib,sys,os,tempfile
from pathlib import Path
import torch
import numpy as np
import scene2,fit2,learn32,measure2
import radiance as r
from contextnet import Context,stencil
from field import probe,stage
from game.proof import codes,floats

RAY=r.ROOT/'.work/scene2/.work'
LIGHT=r.ROOT/'.work/s32-probe/light/data'
def digest(data):return hashlib.sha256(data).hexdigest()
def write(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    tmp=Path(f.name)
    if tmp.read_bytes()!=data:raise IOError('verification')
    tmp.replace(path)
def record(path,obj):
    write(path,(json.dumps(obj,indent=2,allow_nan=False)+'\n').encode())
def features(x):
    return stencil(torch.from_numpy(x).permute(0,3,1,2)).permute(0,2,3,1)

def neutral(seed):
    # Independent grayscale surfaces, variable height and illumination.
    rng=np.random.default_rng(seed)
    y,x=np.indices((44,60))
    wall=rng.uniform(.21,.91)
    l=int(rng.integers(25,38))
    w=int(rng.choice([3,4,9,10]))
    z=2*w
    post=(y>5)&(y<39)&(x>=l)&(x<l+w)
    raw=np.repeat(np.where(post,rng.uniform(.04,.13),wall)[...,None],3,-1).astype('f')
    t=raw.copy()
    t[(y>5)&(y<39)&(x+z>=l)&(x+z<l+w)]*=.8 if w<5 else .4
    return dict(x=raw[None],t=t[None],material=np.ones((1,44,60),int),hud=np.zeros((1,44,60),bool))

def samples(d,rng,count,screen=False):
    x,t=d['x'],d['t']
    valid=~d['hud']&~d.get('ambiguous',np.zeros_like(d['hud']))
    if 'mask' in d:valid&=d['mask']
    if screen:x=floats(codes(x))
    f=features(x)
    ix=np.flatnonzero(valid)
    if not len(ix):raise ValueError('empty scene')
    take=rng.choice(ix,count)
    z=f.reshape(-1,27)[take]
    target=torch.from_numpy(t.reshape(-1,3)[take])
    mat=torch.from_numpy(d['material'].reshape(-1)[take].astype('i'))
    if 'x0' in d:
        age=d['age'] if 'age' in d else measure2.ages(d)
        sel=(age>0)&~d['changed']&(np.abs(d['t']-d['t0']).max(-1)<=1e-5)&valid
        j=np.flatnonzero(sel)
        if j.size:
            k=rng.choice(j,min(600,j.size))
            x0=d['x0']
            f0=features(floats(codes(x0)) if screen else x0)
            return z,target,mat,(f.reshape(-1,27)[k],f0.reshape(-1,27)[k])
    return z,target,mat,None

def bank():
    rng=np.random.default_rng(391)
    dev=[]
    twins=[]
    groups=[]
    def group(data,count):
        rows=[]
        for i,d in enumerate(data):
            a,b,c,p=samples(d,rng,count,i%3==1)
            rows.append((a,b,c))
            if p is not None:twins.append(p)
        groups.append(tuple(torch.cat(z) for z in zip(*rows)))
    for name,root in [('ray',RAY),('light',LIGHT)]:
        def paths(s):
            return scene2.verify(s,root/s) if name=='ray' else learn32.paths(root,s)
        group((fit2.npz(p) for p in paths('train')),14000)
        for p in paths('dev'):
            d=fit2.npz(p)
            a,b,c,_=samples(d,rng,8000)
            dev.append((name,a,b,c))
    def pairset():
        for i in range(8):
            for k in ('cue','decoy'):
                d=probe.pair('train',i,k)
                yield dict(**d,hud=np.zeros_like(d['mat'],bool),material=d['mat'])
    group(pairset(),1152)
    group((neutral(i) for i in range(40)),512)
    group((stage.sequence('train',i) for i in range(8)),10000)
    return groups,tuple(torch.cat(z) for z in zip(*twins)),dev

def fingerprint(bank):
    h=hashlib.sha256()
    for block in [*bank[0],bank[1],*bank[2]]:
        for a in block:
            h.update(a.encode() if isinstance(a,str) else a.numpy().tobytes())
    return h.hexdigest()

def checkpoint(home,state):
    import io
    b=io.BytesIO()
    torch.save(state,b)
    data=b.getvalue()
    key=digest(data)
    path=home/(key+'.pt')
    write(path,data)
    record(home/'resume.json',dict(digest=key,step=state['step']))

def recover(home,cfg):
    info=json.loads((home/'resume.json').read_bytes())
    data=(home/(info['digest']+'.pt')).read_bytes()
    if digest(data)!=info['digest']:raise ValueError('checkpoint digest')
    import io
    d=torch.load(io.BytesIO(data),map_location='cpu',weights_only=True)
    if d['config']!=cfg or info['step']!=d['step'] or not d['optimizer']['state']:raise ValueError('checkpoint recipe')
    return d

@torch.no_grad()
def validation(m,dev):
    rows={}
    for name,a,b,c in dev:
        err=(a[:,:3]+m.predict(a)[-1]-b).abs().mean(1)
        rows.setdefault(name,[]).append([float(err.mean())]+[float(err[c==k].mean()) if (c==k).any() else np.nan for k in range(1,7)])
    return {k:np.nanmean(z,0).tolist() for k,z in rows.items()}

def train(bank,home,v=3,seed=391,steps=1800,stop=None,trace=.12,weights=(832,448,144,128,144),local=False):
    data,twins,dev=bank
    home.mkdir(exist_ok=True,parents=True)
    cfg=dict(version=v,seed=seed,steps=steps,trace=trace,weights=list(weights),local=local,
             data=fingerprint(bank),code=[digest((r.HERE/p).read_bytes()) for p in ('train.py','contextnet.py')])
    torch.manual_seed(seed)
    rng=np.random.default_rng(seed)
    m=Context(v)
    opt=torch.optim.Adam(m.parameters(),lr=.003)
    initial=[t.detach().clone() for t in m.parameters()]
    start=0
    log=[]
    if (home/'resume.json').exists():
        ck=recover(home,cfg)
        m.load_state_dict(ck['model'])
        opt.load_state_dict(ck['optimizer'])
        rng.bit_generator.state=ck['rng']
        torch.set_rng_state(ck['torch'])
        start=ck['step']
        log=ck['log']
    for i in range(start+1,(stop or steps)+1):
        if i==steps*3//4+1:
            for p in opt.param_groups:p['lr']=.0006
        batch=[]
        for n,row in zip(weights,data):
            ids=rng.integers(len(row[0]),size=n)
            batch.append([a[ids] for a in row])
        f,t,mat=map(torch.cat,zip(*batch))
        ix=rng.integers(len(twins[0]),size=192)
        a,b=[u[ix] for u in twins]
        opt.zero_grad()
        d=m.predict(torch.cat((f,a,b)),local=local)[2]
        y=f[:,:3]+d[:len(f)]
        e=y-t
        l=(e*e.new_tensor(r.REC)).sum(1,keepdim=True)
        color=e-l
        robust=(e.square()+1e-6).sqrt().mean()
        clip=(y-y.clamp(0,1)).abs().mean()
        both=(d[-384:-192]-d[-192:]).abs().mean()
        loss=robust+.15*l.abs().mean()+.13*color.abs().mean()+.17*clip+trace*both
        loss.backward()
        opt.step()
        if i in (1,100,400,800,1200,1800,2400,steps) or i%1000==0:
            row=dict(step=i,dev=validation(m,dev),loss=dict(zip(['total','rgb','luma','color','clip','twins'],
                map(lambda a:float(a.detach()),[loss,robust,l.abs().mean(),color.abs().mean(),clip,both]))))
            log.append(row)
            print(home.name,i,[round(q[0],6) for q in row['dev'].values()],flush=True)
            write(home/f'step{i}.lnr',r.encode(m))
        if i%400==0 or i in (stop,steps):
            checkpoint(home,dict(step=i,config=cfg,model=m.state_dict(),optimizer=opt.state_dict(),
                           rng=rng.bit_generator.state,torch=torch.get_rng_state(),log=log))
    if stop and stop<steps:return
    raw=r.encode(m)
    write(home/'model.lnr',raw)
    record(home/'result.json',dict(config=cfg,curve=log,sha256=digest(raw),
             changed=[int((a!=b).sum()) for a,b in zip(initial,m.parameters())]))
    return m

def overfit(b):
    torch.manual_seed(391)
    m=Context(3)
    f,t,_=b[0][0]
    take=(f[:,24]>.999).nonzero()[:32,0]
    a=f[take]
    opt=torch.optim.Adam(m.parameters(),lr=.004)
    values=[]
    for i in range(451):
        opt.zero_grad()
        e=a[:,:3]+m.predict(a)[-1]-t[take]
        if i in (0,100,450):values.append(float(e.abs().mean().detach()))
        e.square().mean().backward()
        opt.step()
    if values[-1]>=values[0]*.3:raise ValueError(values)
    return values

if __name__=='__main__':
    b=bank()
    print('overfit',overfit(b),flush=True)
    for version in [3,2,4]:
        train(b,r.WORK/f'v{version}',version)
