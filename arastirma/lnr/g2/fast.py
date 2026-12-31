"""G2-F, a learned channel-shared, rotation-invariant local edge correction."""
import struct
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from spatial import fnv,sha

class Fast(nn.Module):
    def __init__(self):
        super().__init__()
        self.first=nn.Linear(3,8)
        self.head=nn.Linear(8,1)
        nn.init.uniform_(self.head.weight,-.03,.03)
        nn.init.constant_(self.head.bias,.08)
        nn.init.uniform_(self.first.bias,.01,.2)
    def layers(self,x):
        p=F.pad(x,(1,)*4,'replicate')
        l,r,t,b=p[...,1:-1,:-2],p[...,1:-1,2:],p[...,:-2,1:-1],p[...,2:,1:-1]
        d=(l+r+t+b)*.25-x
        z=torch.stack((d.abs(),(l-r).abs()+(t-b).abs(),((l+r)-(t+b)).abs()),-1)
        h=self.first(z).relu()
        g=self.head(h).squeeze(-1).clamp(0,1)
        return h.permute(0,1,4,2,3),g,d*g
    def forward(self,x):return (x+self.layers(x)[2]).clamp(0,1)

def encode(net):
    a=torch.nn.utils.parameters_to_vector(net.parameters()).detach().numpy().astype('<f4')
    if not np.isfinite(a).all() or abs(a).max()>8:raise ValueError('weights')
    b=a.tobytes()
    return struct.pack('<4s4I',b'LNG2',3,8,41,fnv(b))+b
def decode(data):
    b=data[20:]
    if len(b)!=164 or struct.unpack('<4s4I',data[:20])!=(b'LNG2',3,8,41,fnv(b)):
        raise ValueError('expected LNG2 v3')
    a=np.frombuffer(b,'<f4').copy()
    if not np.isfinite(a).all() or abs(a).max()>8:raise ValueError('weights')
    m=Fast()
    torch.nn.utils.vector_to_parameters(torch.from_numpy(a),m.parameters())
    return m.eval()
def export(m,path):
    b=encode(m)
    if path.exists() and path.read_bytes()!=b:raise FileExistsError(path)
    path.write_bytes(b)
    import json
    meta=dict(sha256=sha(b),format='LNG2-3',width=8,params=41,
              color='linear Rec.709 [0,1]',layout='OI f32le',tensors={k:list(v.shape) for k,v in m.named_parameters()})
    path.with_suffix('.json').write_text(json.dumps(meta,indent=2)+'\n')
    return meta
