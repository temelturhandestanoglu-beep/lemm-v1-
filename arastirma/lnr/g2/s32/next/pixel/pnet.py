"""Pixel LNG3 15..21. Current frame only. UI and masks live outside this module."""
from pathlib import Path
import hashlib
import torch
from torch import nn
import numpy as np
import radiance as r
from projection import features
from contextnet import Context

HERE=Path(__file__).resolve().parent
WORK=r.ROOT/'.work/pixel'
HEADER=r.HEADER
checksum=r.checksum
ROOT=r.ROOT

def rgb(d):
    l,a,b=d.split(1,-1)
    return l+torch.cat((a,-(.2126*a+.0722*b)/.7152,b),-1)

def physical(x,z,t):
    return ((x[...,:3]+z['delta']-t).square()+1e-6).sqrt().mean()

def detached_control(z,x,t):
    n=len(t)//2
    d=torch.cat((z['direct'][:n],z['film'][n:])).requires_grad_(True)
    return (x[...,:3]+d-t).abs().mean()

def intervene(g,op):
    if op=='zero':return torch.zeros_like(g)
    if op=='one':return torch.ones_like(g)
    if op=='mean':return g.mean(tuple(range(1,g.ndim-1)),keepdim=True).expand_as(g)
    if op=='shuffle':
        seed=torch.Generator().manual_seed(391)
        a=g.flatten(1,-2)
        return a[:,torch.randperm(a.size(1),generator=seed)].view_as(g)
    return g

class Pixel(nn.Module):
    def __init__(self,version,w=None,init=True):
        super().__init__()
        self.version=version
        self.w=w=w or (48 if version<=16 else 24)
        if version in (15,16) and w==48:
            self.direct=Context(12)
            self.film=Context(12)
            if init:
                p=HERE.parent/'models/r42.lnr'
                if hashlib.sha256(p.read_bytes()).hexdigest()!='073bdf069e338602ce8484b0ce1a785618dfbeef95a72cad7fe28f8a59ab403e':
                    raise ValueError('R42')
                m=r.load(p)
                for a,b in ((self.direct,m.direct),(self.film,m.film)):a.load_state_dict(b.state_dict())
            self.direct.requires_grad_(False)
            self.film.requires_grad_(False)
            self.selector=nn.Sequential(nn.Linear(24,12),nn.ReLU(),nn.Linear(12,1))
            with torch.no_grad():
                self.selector[2].weight.mul_(.35)
                self.selector[2].bias.zero_()
        elif version in (17,18,19,20,21) and w in (12,16,24,32):
            self.a=nn.Linear(24,w)
            self.b=nn.Linear(w,w)
            self.out=nn.Linear(w,12)
            self.cast=nn.Linear(2,1,bias=False)
            with torch.no_grad():
                self.out.weight.mul_(.12)
                self.out.bias.zero_()
                self.out.weight[9:].zero_()
                self.cast.weight.zero_()
        else:raise ValueError('unsupported pixel architecture')

    def parts(self,f,op='normal'):
        if op not in ('normal','mean','shuffle','zero','one','nores','center','near','far','nosupport','noshadow'):
            raise ValueError('intervention')
        if op in ('center','near','far','nosupport','noshadow'):
            f=f.clone()
            if op=='near':f[...,12:24]=0
            if op=='far':f[...,6:12]=0
            if op=='center':
                f[...,6:24]=0
                f[...,24]=1
                f[...,25:]=0
            if op=='nosupport':f[...,24]=1
            if op=='noshadow':f[...,25:]=0
        if self.version<=16:
            direct=self.direct.predict(f)[-1]
            film=self.film.predict(f)[-1]
            raw=.5+self.selector(f[...,:24])
            if self.version==16:
                if f.ndim<3:raise ValueError('global control needs frames')
                raw=intervene(raw,'mean')
            g=intervene(raw.clamp(0,1),op)
            free=torch.zeros_like(film)
        else:
            v=self.out(self.b(self.a(f[...,:24]).relu()).relu())
            raw=.5+v[...,6:(9 if self.version in (19,21) else 7)]
            g=intervene(raw.clamp(0,1),op)
            mask=f[...,24:25]
            cast=self.cast(f[...,25:])*(1-mask)
            c=torch.cat((cast,torch.zeros_like(cast),torch.zeros_like(cast)),-1)
            film=v[...,:3]*mask+c
            direct=v[...,3:6]*mask+c
            free=v[...,9:12].clamp(-.1,.1)*mask if self.version>=20 and op!='nores' else torch.zeros_like(film)
            if self.version==18:
                direct=film
                g=torch.zeros_like(g)
            if self.version==18 and op in ('mean','shuffle','zero'):film=direct=intervene(film,op)
        delta=film+g*(direct-film)+free
        if self.version>=17:delta,film,direct,free=map(rgb,(delta,film,direct,free))
        return dict(delta=delta,gate=g,raw_gate=raw,film=film,direct=direct,free=free)

    def layers(self,x):
        f=features(x).permute(0,2,3,1)
        z=self.parts(f)
        return tuple(v.permute(0,3,1,2) for v in (f,z['gate'],z['delta']))

    def forward(self,x):return x+self.layers(x)[-1]

def encode(m):
    a=nn.utils.parameters_to_vector(m.parameters()).detach().cpu().numpy().astype('<f4')
    if not np.isfinite(a).all() or abs(a).max()>8:raise ValueError('nonfinite/out of range')
    b=a.tobytes()
    return HEADER.pack(b'LNG3',m.version,m.w,len(a),checksum(b),1,709,1,0,32,3,3)+b

def decode(data):
    if len(data)<48:raise ValueError('short file')
    magic,v,w,n,check,*flags=HEADER.unpack_from(data)
    b=data[48:]
    if magic!=b'LNG3' or flags!=[1,709,1,0,32,3,3] or len(b)!=4*n or checksum(b)!=check or not w:raise ValueError('header')
    with torch.random.fork_rng(devices=[]):m=Pixel(v,w,False)
    if n!=sum(t.numel() for t in m.parameters()):raise ValueError('size')
    a=np.frombuffer(b,'<f4').copy()
    if not np.isfinite(a).all() or abs(a).max()>8:raise ValueError('weights')
    nn.utils.vector_to_parameters(torch.from_numpy(a),m.parameters())
    return m.eval()

def load(path):return decode(Path(path).read_bytes())

@torch.no_grad()
def maps(m,x,intervention='normal'):
    if x.ndim==3:return {k:v[0] for k,v in maps(m,x[None],intervention).items()}
    if x.ndim!=4 or x.shape[-1]!=3 or not np.isfinite(x).all() or x.min()<0 or x.max()>1:
        raise ValueError('expected linear NHWC')
    block=max(1,150000//(x.shape[1]*x.shape[2]))
    rows=[m.parts(features(r.tensor(x[i:i+block])).permute(0,2,3,1),intervention)
          for i in range(0,len(x),block)]
    return {k:torch.cat([z[k] for z in rows]).numpy() for k in rows[0]}

def pre(m,x,intervention='normal'):
    d=maps(m,x,intervention)['delta']
    return d,x+d

def infer(m,x,intervention='normal'):return pre(m,x,intervention)[1].clip(0,1)
