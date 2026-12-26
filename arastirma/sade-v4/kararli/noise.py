"""Input quantization, one-code noise, and low-contrast detail. Numerical probes only."""
import sys,json,argparse
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'denge'))
import flicker_cpu as f
import numpy as np
f.init(argparse.Namespace(lab=D.parent/'isik',candidate=D/'candidates.py',batch='with_control'))
f.selfcheck()
orig=f.field
labels=['neutral','static_rgb','mono','rgb','sparse','faint','line','sat8','pan8','line8','steps','dither']
def field(label,i,event=False):
    assert not event
    shift=label in ('pan8','line8')
    off=.375*i if shift else 0.
    x=f.q.C+off;y=f.q.R
    if label in ('pan8','sat8'):
        raw,off,dx=orig('sat' if label=='sat8' else 'pan38',i)
        return np.rint(raw*255.)/255.,off,dx
    base=16.+np.floor(x/32.)
    a=base[...,None]+np.array([2.,3.,0.])
    rng=np.random.default_rng(4124+(0 if label=='static_rgb' else i+f.WARM))
    if label in ('mono','rgb','static_rgb'):
        a+=rng.integers(-1,2,size=(*x.shape,1 if label=='mono' else 3))
    if label=='sparse':
        a+=rng.choice([-1,0,1],size=(*x.shape,1),p=[.05,.90,.05])
    if label in ('faint','line','line8'):
        v=1 if label=='faint' else 5
        a+=v*(abs(np.sin((x+.39*y)*np.pi/11))<.16)[...,None]
    if label=='steps':a+=np.clip(np.rint(4.+4.*np.sin(i*.56+x*.018)),0,8)[...,None]*np.array([1.,0.,-1.])
    if label=='dither':
        a+=((x+y+i)%2)[...,None]
    return a/255.,off,.375 if shift and i>-f.WARM else 0.
def activation(src):
    import candidates as c
    v=list(c.m.star(src))
    r=[np.max(abs(src-j),-1) for j in v]
    w=np.maximum(c.smooth(.02/255.,.30/255.,sum(r)-np.maximum.reduce(r)),c.smooth(12/255.,20/255.,np.ptp(src,-1)))
    span=np.maximum.reduce([src,*v]).max(-1)-np.minimum.reduce([src,*v]).min(-1)
    g=c.smooth(6.001/255.,24./255.,span)
    h=c.smooth(6.001/255.,11./255.,span)
    return np.stack([w,g,h],-1)[5:-5,6:-6]
f.field=field
maps={};cases={};avg={}
for label in labels:
    raw=np.stack([field(label,i)[0] for i in range(f.N)])
    samples=np.stack([activation(s) for s in raw])
    half=np.stack([activation(s.astype(np.float16).astype(float)) for s in raw])
    maps[label]={}
    for k,z in [('fp',samples),('half',half)]:
        maps[label][k]=dict(active=np.mean(z>0.,axis=(0,1,2)).tolist(),avg=np.mean(z,axis=(0,1,2)).tolist(),
                    drift=np.mean(abs(np.diff(z,axis=0)),axis=(0,1,2)).tolist(),peak=z.max(axis=(0,1,2)).tolist())
    out=cases[label]={}
    for op in f.q.MODELS:
        for ph in (0,1):
            z=f.render_stream(label,op,ph,False)
            diff=z[:,:,:-2]-z[:,:,-1,None]
            row=f.metrics(diff[:,0],diff[:,1])
            row['gradient']=f.norm(np.diff(diff[:,0],axis=-2)).tolist()
            row['out_step']=f.norm(np.diff(z[:,0,:-2],axis=0)).tolist()
            row['round_step']=f.norm(np.diff(z[:,1,:-2],axis=0)).tolist()
            row['additional']=f.norm(np.diff(z[:,0,:-2]-z[:,0,:1],axis=0)).tolist()
            out[f'{op}/{ph}']=row
    avg[label]={k:np.mean([r[k] for r in out.values()],0).tolist() for k in row}
    print(label,'activation',np.round(maps[label]['fp']['active'],5),'output step',np.round(avg[label]['out_step'],5),flush=True)
count=dict(streams=len(labels)*4,steps=len(labels)*4*(f.WARM+f.N),transitions=len(labels)*4*(f.N-1),pixels=928)
(D/'evidence/noise.json').write_text(json.dumps(dict(names=f.names,counts=count,activation=maps,mean=avg,cases=cases),allow_nan=False)+'\n')
