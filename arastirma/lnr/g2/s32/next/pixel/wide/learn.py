"""Closed-form exposure correction at two native scales, keeping local chroma."""
import torch,numpy as np,json
from field import probe
from pnet import HERE,WORK,load,r
from pbank import tag,sha
from multiscale import taps
from sealed import digest
from train import record
from game.proof import codes,floats
from integrity import must
import gallery

P17=HERE/'models/p17.lnr'
T1=taps(1,1);T3=taps(3,3)
def descriptor(f,g):
    return torch.cat([torch.ones_like(f[...,:1]),f[...,6:9].mean(-1,keepdim=True),
                      (f[...,12:15]-g[...,12:15]).abs().mean(-1,keepdim=True),
                      f[...,24:25],g[...,24:25]],-1)

@torch.no_grad()
def parts(m,x):
    z=r.tensor(x)
    f=T1(z).permute(0,2,3,1);g=T3(z).permute(0,2,3,1)
    v=m.parts(f)['delta'];w=m.parts(g)['delta']
    wide=(w-v)@v.new_tensor(r.REC)
    return descriptor(f,g),f[...,:3]+v,wide

def scenes(split,i):
    for k in ('cue','decoy'):
        for scale in (1,3):
            y,x=(np.indices((108,108),dtype='d')-53.5)/scale
            d=probe._render(probe.recipe(split,i),x,y,k)
            mask=np.zeros(x.shape,bool);mask[44:64,44:64]=True
            yield k+str(scale),d['x'],d['t'],mask
    d=gallery.panel(split,i,h=88,w=112,k=5)
    yield 'door',np.stack([d['x'],d['x0']]),np.stack([d['t'],d['t0']]),d['stable']

def design(m):
    stats={}
    for i in range(8):
        for key,x,t,mask in scenes('train',i):
            if i%2:x=floats(codes(x))
            q,local,b=parts(m,x)
            z=torch.from_numpy(t)-local
            a=(q*b[...,None])[:,mask].double()
            y=z[:,mask].double().mean(-1)
            # Absolute luma and the physical change between the two illuminations.
            aa=torch.cat([a[0],a[1],a[1]-a[0]])
            yy=torch.cat([y[0],y[1],y[1]-y[0]])
            v=torch.cat([aa,yy[:,None]],-1)
            stats.setdefault(key,[]).append((v.T@v)/len(v))
    return {k:torch.stack(v).mean(0) for k,v in stats.items()}

def fit():
    torch.set_num_threads(1)
    m=load(P17)
    cov=design(m)
    # Five-dimensional, single FP64 ridge solve. Repeatable from sufficient statistics.
    g=sum(cov.values())/len(cov)
    a=g[:5,:5]+torch.eye(5,dtype=torch.float64)*1.e-6
    v=torch.linalg.solve(a,g[:5,5])
    must((a@v-g[:5,5]).abs().max()<1.e-11,'fit')
    pins=dict(source=tag(HERE/'wide/learn.py'),body=tag(P17),features=tag(HERE/'multiscale.py'),
              gallery=tag(HERE/'gallery.py'),probe=tag(HERE.parent/'field/probe.py'),
              split='train',optimizer='1 FP64 normal solve',trainable='5 scalar luma coefficients',
              data=sha(g.numpy().tobytes()),precision='fp32',device='cpu',family='field / gallery train',
              seed='analytic',measure='paired light and shutter at scales 1 and 3',architecture='P20-D3')
    return dict(weights=v.float().tolist(),recipe=pins,task=digest(pins),moments={k:v.tolist() for k,v in cov.items()},
                model='p20',accepted=False)

def predict(m,x,params):
    q,y,d=parts(m,x)
    w=(q@q.new_tensor(params)).clip(0,1)
    return (y+(d*w)[...,None]).clamp(0,1).numpy()

@torch.no_grad()
def evaluate(gate):
    torch.set_num_threads(1)
    m=load(P17)
    rows=[]
    for i in range(8):
        for key,x,t,mask in scenes('dev',i):
            for signal in ('fp32','srgb8'):
                if signal!='fp32':x=floats(codes(x))
                q,y,d=parts(m,x)
                w=(q@q.new_tensor(gate['weights'])).clip(0,1)
                item=dict(kind=key,family=i,signal=signal,gate=float(w.mean()),spread=float(w.std()),
                          off=float((w==0).float().mean()),full=float((w==1).float().mean()))
                for label,weight in [('p17',0.),('p20',w),('mean',w.mean()),('full',1.)]:
                    f=(y+(d*weight)[...,None]).clip(0,1).numpy()
                    if signal!='fp32':f=floats(codes(f))
                    item[label]=dict(mae=float(abs(f-t)[:,mask].mean()),
                        change=float(abs((f[1]-f[0])-(t[1]-t[0]))[mask].mean()))
                rows.append(item)
    return dict(dev=rows,task=gate['task'],accepted=False)
if __name__=='__main__':
    root=WORK/'wide'
    root.mkdir(exist_ok=True)
    g=fit()
    record(root/'gate.json',g)
    print(g['weights'],flush=True)
    record(root/'paired.json',evaluate(g))
