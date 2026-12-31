"""One FP32 pixel model. Temporal input is geometry only."""
from pathlib import Path
import hashlib
import numpy as np
import torch
from torch import nn
import gmformat, pnet

HERE=Path(__file__).resolve().parent
WORK=pnet.ROOT/'.work/geometry_motion'
PARENT=HERE.parent/'models/p07m.lnr'
PARENT_SHA='e7f694da96ac23a230699f875fb716ba4e001dda86ac7e4b09e98695aba5605e'
NEAR=((1,0),(-1,0),(0,1),(0,-1))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def features(x):
    return pnet.features(pnet.r.tensor(x)).permute(0,2,3,1)

def raster(clip,viewport):
    x,y,w,h=viewport
    if not np.isfinite(clip).all() or clip[3]<=1e-8:raise ValueError('invalid clip W')
    return np.array([x+w*(1+clip[0]/clip[3])/2-.5,y+h*(1-clip[1]/clip[3])/2-.5])

def backward(p,v,size,now=(0,0),old=(0,0),baked=True):
    q=np.add(p,v)+(0 if baked else np.subtract(old,now))
    if np.isfinite(q).all() and np.all((q>=0)&(q<=np.array(size)-1)):return q

def footprint(v,prev,z):
    """Never interpolate two unrelated depths to invent a match."""
    n,h,w=z.shape
    u=np.arange(w,dtype='f')+v[...,0]
    t=np.arange(h,dtype='f')[:,None]+v[...,1]
    valid=(u>=0)&(t>=0)&(u<=w-1)&(t<=h-1)&np.isfinite(z)&(z>0)
    u,t=np.where(valid,u,0),np.where(valid,t,0)
    i=u.astype('i')
    j=t.astype('i')
    for dy in (0,1):
        for dx in (0,1):
            r=np.minimum(h-1,j+dy)
            c=np.minimum(w-1,i+dx)
            weight=((1-abs(t-(j+dy)))*(1-abs(u-(i+dx)))).astype('f')
            d=prev[np.arange(n)[:,None,None],r,c]
            good=valid & np.isfinite(d) & (d>0)
            same=good & (abs(d-z)<=1e-5+.0075*z)
            yield r,c,weight*same,weight*good,weight*(good&(d<z-(1e-5+.0075*z)))

def shift(a,dx,dy):
    _,h,w=a.shape[:3]
    return a[:,np.clip(np.arange(h)+dy,0,h-1)[:,None],np.clip(np.arange(w)+dx,0,w-1)]

def geo(x,d,v,prev,z,radius=0,flags=7):
    n,h,w=x.shape[:3]
    if d is None or not flags&1:d=np.zeros((n,h,w),'f')
    if v is None or not flags&2:v=np.full((n,h,w,2),np.nan,'f')
    if d.shape!=(n,h,w) or v.shape!=(n,h,w,2):raise ValueError('unregistered geometry')
    valid=np.isfinite(d)&(d>0)
    d=np.where(valid,d,0).astype('f')
    a,b=v[...,0]+np.arange(w),v[...,1]+np.arange(h)[:,None]
    ok=(a>=0)&(a<=w-1)&(b>=0)&(b<=h-1)
    mv=np.where(ok[...,None],v,0).astype('f')
    seen=covered=np.zeros_like(d)
    if flags&7==7 and prev is not None and z is not None:
        for _,_,s,_,c in footprint(v,prev,z):
            seen=seen+s
            covered=covered+c
    rows=[]
    diff=np.zeros_like(d)
    for i,j in NEAR:
        q=shift(d,i,j)
        rows.append(np.where(valid&(q>0),((q-d)*10/np.maximum(d,1e-6)).clip(-1,1),0))
        diff=np.maximum(diff,np.where(ok&shift(ok,i,j),abs(mv-shift(mv,i,j)).max(-1),0))
    # Resolution-independent normalisation, preserving the original pixel vectors for lookup.
    scale=min(.25,45/h)
    rows.extend([(mv[...,k]*scale).clip(-1,1) for k in (0,1)])
    rows.extend([(diff*2*scale).clip(0,1),valid,ok,seen*valid,covered*valid])
    far=np.zeros_like(d)
    if radius:
        l=x@np.array([.2126,.7152,.0722],'f')
        r=radius if radius!=180 else max(1,int(h/12+.5))
        for i,j in NEAR:
            # Different surface can explain lighting but cannot transfer hue.
            weight=np.ones_like(l)
            for stride in (max(1,r//3),max(1,2*r//3),r):
                q=shift(d,i*stride,j*stride)
                weight=np.minimum(weight,np.where((q>0)&valid&(abs(q-d)<.04*d),1.,.125))
            far+=weight*(shift(l,r*i,r*j)-l)/4
    return torch.from_numpy(np.stack(rows+[far],-1).astype('f'))

class Net(nn.Module):
    def __init__(self,flags=3,radius=0,hidden=12,scratch=False):
        super().__init__()
        if sha(PARENT)!=PARENT_SHA:raise ValueError('P07m identity')
        self.rgb=pnet.Pixel(20,24,False) if scratch else pnet.load(PARENT)
        self.flags,self.radius,self.hidden=flags,radius,hidden
        self.branch=nn.Sequential(nn.Linear(24,hidden),nn.ReLU(),nn.Linear(hidden,4))
        nn.init.zeros_(self.branch[2].weight)
        nn.init.zeros_(self.branch[2].bias)

    def delta(self,f,u):
        if f.shape[-1]!=27 or u.shape[-1]!=12:raise ValueError('named feature width')
        x=f[...,:3]
        rank=f[...,24:25]
        if self.flags&8:
            # Far context ablation. Preserve intrinsic colour, avoid rank leaking across objects.
            f=torch.cat((f[...,:12],torch.zeros_like(f[...,12:24]),
                (80*(x.amax(-1,True)-x.amin(-1,True))).clamp(0,1),torch.zeros_like(f[...,25:27])),-1)
        delta=self.rgb.parts(f)['delta']
        inp=torch.cat((delta*4,f[...,:9],u),-1)
        response=self.branch(inp)
        corr=response[...,:3]*.10
        if self.flags&64:corr=pnet.rgb(corr)
        adj=delta*(1+response[...,3:4].clamp(-1,1))+corr*f[...,24:25]
        if self.flags&16:
            chroma=x.amax(-1,True)-x.amin(-1,True)
            adj=adj*(40*chroma-.20).clamp(0,1)
        if self.flags&32:
            adj=adj*(.1+.9*u[...,7:8])
        if self.flags&128:
            # The lifted rank is ill-conditioned on a quantized two-colour segment.
            # Fail closed on low evidence; preserve the original RGB body elsewhere.
            trust=((rank-.2)*1.25).clamp(0,1)
            adj=adj*trust
            # Limit excursions at the display endpoints in linear light.
            adj=torch.maximum(torch.minimum(adj,.96*(1-x)),-.96*x)
        return adj

def encode(m):
    raw=nn.utils.parameters_to_vector(m.parameters()).detach().numpy().astype('<f4').tobytes()
    data=gmformat.HEADER.pack(b'LGM1',31,24,len(raw)//4,pnet.checksum(raw),1,709,24,
                              m.flags,32,m.radius,m.hidden)+raw
    gmformat.parse(data,'GM')
    return data

def decode(data):
    s=gmformat.parse(data,'GM')
    with torch.random.fork_rng(devices=[]):
        model=Net(s['flags'],s['radius'],s['hidden'])
    nn.utils.vector_to_parameters(torch.from_numpy(np.frombuffer(data[48:],'<f4').copy()),model.parameters())
    return model.eval()

def load(path):return decode(Path(path).read_bytes())

@torch.no_grad()
def pre(model,x,d=None,v=None,prev=None,z=None):
    if x.ndim==3:
        return pre(model,x[None],*[None if a is None else a[None] for a in (d,v,prev,z)])[0]
    if x.ndim!=4 or x.shape[-1]!=3 or not np.isfinite(x).all() or x.min()<0 or x.max()>1:
        raise ValueError('expected linear Rec.709')
    block=max(1,150000//(x.shape[1]*x.shape[2]))
    result=[]
    for i in range(0,len(x),block):
        xx=x[i:i+block].astype('f',copy=False)
        args=[None if t is None else t[i:i+block] for t in (d,v,prev,z)]
        f=features(xx)
        delta=model.delta(f,geo(xx,*args,model.radius,model.flags))
        result.append(xx+delta.numpy())
    return np.concatenate(result)

def infer(*args,**kw):return pre(*args,**kw).clip(0,1)
