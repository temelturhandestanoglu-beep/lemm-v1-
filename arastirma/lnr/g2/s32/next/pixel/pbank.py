"""Deterministic train-only full images. Cut after teacher prediction. No exam access."""
import hashlib,json,os
from pathlib import Path
import numpy as np
import torch
import train,scene2,learn32,fit2,spatial,measure2
from pnet import HERE,WORK,features,r
from field import stage,probe
from game.proof import codes,floats

def sha(b):return hashlib.sha256(b).hexdigest()
def tag(p):return sha(p.read_bytes())

def sources():
    return {str(p.relative_to(r.ROOT)):tag(p) for p in (
        HERE/'pbank.py',HERE.parent/'contextnet.py',HERE.parent/'projection.py',
        HERE.parent/'radiance.py',HERE.parent/'field/stage.py',HERE.parent/'field/probe.py',
        train.RAY/'train/manifest.json',train.LIGHT/'train/manifest.json',r.ROOT/'models/s32.g2',
        *(HERE.parent/'models'/f'r{i}.lnr' for i in (42,50,52)))}

def frames():
    for k,paths in [('ray',scene2.verify('train',train.RAY/'train')),('light',learn32.paths(train.LIGHT,'train'))]:
        for i,p in enumerate(paths):
            d=fit2.npz(p)
            yield k,p.stem,d,[4,10,11,12,18,20]
    for i in range(8):
        yield 'field',probe.FAMILIES['train'][i],stage.sequence('train',i),[4,10,11,12,18,20]

@torch.no_grad()
def expert(m,x,f):
    a,b=(part.predict(f)[2] for part in (m.direct,m.film))
    w=m.weight(x)[:,None,None,:]
    return f[...,:3]+(b+w*(a-b))

def screen(y,t,x,edge):
    u=y-x
    b=t-x
    # Energy, direction, absence of clipping, non-edge and texture safety.
    ok=((b*b).sum(-1)>=.0001)&((b*u).sum(-1)>0)&((u*u).sum(-1)<=(b*b).sum(-1))
    ok&=(y.amin(-1)>=0)&(y.amax(-1)<=1)&((y-t).abs().sum(-1)<b.abs().sum(-1))
    ok&=~edge
    for axis in (1,2):
        error=lambda a:((a-a.roll(1,axis))-(t-t.roll(1,axis))).abs().mean(-1)
        ok&=error(y)<=error(x)+.001
    return torch.where(ok,(y-t).abs().mean(-1),torch.ones_like(ok,dtype=t.dtype))

@torch.no_grad()
def prepare():
    rng=np.random.default_rng(391)
    models=[r.load(HERE.parent/'models'/f'r{i}.lnr') for i in (42,50,52)]
    s=spatial.decode((r.ROOT/'models/s32.g2').read_bytes())
    blocks=[]
    rows=[]
    for j,(domain,name,d,idx) in enumerate(frames()):
        x,x0,t,t0=[d[k][idx] for k in ('x','x0','t','t0')]
        if j%2:x,x0=floats(codes(x)),floats(codes(x0))
        n,h,w,c=x.shape
        valid=~d['hud'][idx]
        z=d['material'][idx]
        a=measure2.ages(d)[idx]
        _,old=measure2._carry(d,measure2._timeline(d),True)
        old=old[idx]
        q=r.tensor(np.concatenate([x,x0]))
        f=features(q).permute(0,2,3,1)
        head,back=f.chunk(2)
        goal=torch.from_numpy(t)
        edge=np.zeros_like(valid)
        for axis in (1,2):
            for sign in (-1,1):
                edge|=np.roll(d['id'][idx],sign,axis)!=d['id'][idx]
        teachers=[expert(m,q,f) for m in models]+[s(q).permute(0,2,3,1)]
        limits=[screen(y[:n],goal,head[...,:3],torch.from_numpy(edge)) for y in teachers]
        stable=valid&~d['changed'][idx]&(np.max(abs(x-x0),-1)<=1e-6)&(np.max(abs(t-t0),-1)<=1e-6)
        drift=old-t0
        norm=np.linalg.norm(drift,axis=-1,keepdims=True)
        sign=drift/np.maximum(norm,.02)
        age=np.where(stable&(norm[...,0]>=.02),a,0)
        normal=torch.from_numpy(sign)
        for k in (1,2):
            a1,b1=teachers[k].clip(0,1).chunk(2)
            limits.append((((a1-b1)*normal).sum(-1)*(1 if k==1 else -1)).relu())
        ids=[]
        for i in range(n):
            def choose(mask,count):
                choices=np.flatnonzero(mask&valid[i])
                if not len(choices):choices=np.flatnonzero(valid[i])
                return rng.choice(choices,count)
            ids.append(np.concatenate([*(choose(z[i]==k,24) for k in range(1,7)),
                         choose(age[i]>0,36),choose(edge[i],24),choose(valid[i],52)]))
        ids=np.stack(ids)
        yy,xx=ids//w,ids%w
        ii=np.arange(n)[:,None]
        ind=(ii,yy,xx)
        xn=np.minimum(w-1,xx+1)
        mv=d['mv'][idx][ind]
        py=np.rint(yy+mv[...,1]).astype(int).clip(0,h-1)
        px=np.rint(xx+mv[...,0]).astype(int).clip(0,w-1)
        prev=(np.maximum(ii-1,0),py,px)
        same=(np.diff(np.r_[-99,idx])[:,None]==1)&d['valid'][idx][ind]&~d['mixed'][idx][ind]
        same&=d['id'][idx][prev]==d['id'][idx][ind]
        pieces=[head[ind],back[ind],goal[ind],torch.from_numpy(t0[ind]),normal[ind],
                torch.stack([v[ind] for v in limits],-1),
                torch.from_numpy(np.stack([z[ind],stable[ind],age[ind],edge[ind],same,
                                         np.linalg.norm(mv,axis=-1)>.05],-1).astype('f')),
                head[ii,yy,xn],goal[ii,yy,xn],head[prev],goal[prev]]
        blocks.append(torch.cat(pieces,-1).float())
        rows.append(dict(domain=domain,family=name,ticks=idx,transfer='srgb8' if j%2 else 'fp32',
            x=sha(x.tobytes()),t=sha(t.tobytes()),teachers=[dict(raw=sha(y.numpy().tobytes()),
            screen=sha(codes(y.clamp(0,1).numpy()).tobytes())) for y in teachers],
            safe=[int((v<1).sum()) for v in limits[:4]]))
        if j%8==0:print('train',j,domain,flush=True)
    return torch.cat(blocks),rows

def bank(root=WORK):
    path=root/'train.pt'
    meta=root/'train.json'
    src=sources()
    if not meta.exists():
        if path.exists():raise ValueError('unsealed bank')
        b,rows=prepare()
        tmp=path.with_suffix('.partial')
        torch.save(b,tmp)
        os.replace(tmp,path)
        train.record(meta,dict(source=src,sha256=tag(path),data=sha(b.numpy().tobytes()),shape=list(b.shape),rows=rows))
    cfg=json.loads(meta.read_bytes())
    if src!=cfg['source'] or tag(path)!=cfg['sha256']:raise ValueError('training source changed')
    b=torch.load(path,weights_only=True)
    if sha(b.numpy().tobytes())!=cfg['data'] or not torch.isfinite(b).all():raise ValueError('bad samples')
    return b,cfg

if __name__=='__main__':print(bank()[0].size())
