"""LNG3. FP32 NCHW internally. All RGB values linear Rec.709."""
import struct
from pathlib import Path
import numpy as np
import torch
from torch import nn
def checksum(b):
    h=2166136261
    for v in b:h=((h^v)*16777619)&0xffffffff
    return h

def tensor(a):
    return torch.from_numpy(np.ascontiguousarray(a,dtype=np.float32)).permute(0,3,1,2)

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
WORK=ROOT/'.work/lumen'
REC=(.2126,.7152,.0722)
HEADER=struct.Struct('<4s11I')

def luma(x):
    return sum(a*b for a,b in zip(REC,x.split(1,1)))

def restore(l,c):
    r,b=c.split(1,1)
    return l+torch.cat((r,-(REC[0]*r+REC[2]*b)/REC[1],b),1)

class Dual(nn.Module):
    w=32
    version=1
    def __init__(self,mode='guard'):
        super().__init__()
        self.mode=mode
        self.first=nn.Conv2d(3,32,3,padding=1,padding_mode='replicate')
        self.second=nn.Conv2d(32,32,3,padding=1,padding_mode='replicate')
        self.light=nn.Conv2d(32,1,1)
        self.color=nn.Conv2d(32,2,1)

    @torch.no_grad()
    def init(self,m):
        for a,b in [(self.first,m.first),(self.second,m.second)]:
            a.load_state_dict(b.state_dict())
        for name in ['weight','bias']:
            t=getattr(m.head,name)
            y=sum(a*b for a,b in zip(REC,t.split(1)))
            getattr(self.light,name).copy_(y)
            getattr(self.color,name).copy_(t[[0,2]]-y)
        return self

    def layers(self,x):
        a=self.first(x).relu()
        b=self.second(a).relu()
        l=self.light(b)
        c=self.color(b)
        if self.mode=='guard':
            c=c*((x.amax(1,keepdim=True)-x.amin(1,keepdim=True))*40).clamp(0,1)
        if self.mode=='light':c=c*0
        if self.mode=='color':l=l*0
        return a,b,restore(l,c)

    def forward(self,x):
        return x+self.layers(x)[-1]

def new(version):
    if version==1:return Dual()
    if version==14:
        from projection import Projected
        return Projected()
    if version==13:
        from frame import Adaptive
        return Adaptive()
    from contextnet import Context
    return Context(version)

def encode(m):
    if isinstance(m,Dual) and m.mode!='guard':raise ValueError('pilot export requires guard')
    a=nn.utils.parameters_to_vector(m.parameters()).detach().numpy().astype('<f4')
    if not np.isfinite(a).all() or abs(a).max()>8:raise ValueError('weights')
    raw=a.tobytes()
    # OIHW, linear Rec.709, RGB pre-HUD, no history, 32-bit, 3 input/output channels.
    return HEADER.pack(b'LNG3',m.version,m.w,len(a),checksum(raw),1,709,1,0,32,3,3)+raw

def load(path):
    data=Path(path).read_bytes()
    if len(data)<48:raise ValueError('short')
    magic,v,w,n,check,*layout=HEADER.unpack_from(data)
    if magic!=b'LNG3' or layout!=[1,709,1,0,32,3,3]:raise ValueError('format')
    m=new(v)
    if w!=m.w or len(data)!=48+4*n or sum(t.numel() for t in m.parameters())!=n:raise ValueError('shape')
    raw=data[48:]
    if checksum(raw)!=check:raise ValueError('digest')
    a=np.frombuffer(raw,'<f4').copy()
    if not np.isfinite(a).all() or abs(a).max()>8:raise ValueError('weights')
    nn.utils.vector_to_parameters(torch.from_numpy(a),m.parameters())
    return m.eval()

@torch.no_grad()
def pre(m,x):
    if x.ndim!=4 or x.shape[-1]!=3 or not np.isfinite(x).all() or x.min()<0 or x.max()>1:raise ValueError('linear NHWC')
    bs=max(1,150000//(x.shape[1]*x.shape[2]))
    d=np.concatenate([m.layers(tensor(x[i:i+bs]))[-1].permute(0,2,3,1).numpy()
                      for i in range(0,len(x),bs)])
    return d,x+d

def infer(m,x):
    if x.ndim==3:return infer(m,x[None])[0]
    return pre(m,x)[1].clip(0,1)
