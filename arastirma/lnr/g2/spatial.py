"""Full resolution G2-S, linear Rec.709. OIHW flat parameters."""
import hashlib, json, struct, sys, time, resource
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

def sha(b):
    return hashlib.sha256(b).hexdigest()

class Net(nn.Module):
    def __init__(self,w=8):
        super().__init__()
        self.w=w
        self.first=nn.Conv2d(3,w,3,padding=1,padding_mode='replicate')
        self.second=nn.Conv2d(w,w,3,padding=1,padding_mode='replicate')
        self.head=nn.Conv2d(w,3,1)
        nn.init.uniform_(self.head.weight,-.035,.035)
        nn.init.zeros_(self.head.bias)
    def layers(self,x):
        a=self.first(x).relu()
        b=self.second(a).relu()
        return a,b,self.head(b)
    def forward(self,x):
        return x+self.layers(x)[-1]

def fnv(b):
    h=2166136261
    for v in b: h=((h^v)*16777619)&0xffffffff
    return h

def encode(net):
    a=torch.nn.utils.parameters_to_vector(net.parameters()).detach().numpy().astype('<f4')
    if not np.isfinite(a).all() or abs(a).max()>8: raise ValueError('invalid parameters')
    b=a.tobytes()
    return struct.pack('<4s4I',b'LNG2',2,net.w,len(a),fnv(b))+b

def decode(data):
    if len(data)<20: raise ValueError('short model')
    magic,v,w,n,checksum=struct.unpack('<4s4I',data[:20])
    b=data[20:]
    if magic!=b'LNG2' or v!=2 or w not in (8,16,32) or n!=9*w*w+32*w+3 or len(b)!=4*n or fnv(b)!=checksum:
        raise ValueError('expected intact LNG2 v2')
    a=np.frombuffer(b,'<f4').copy()
    if not np.isfinite(a).all() or abs(a).max()>8: raise ValueError('weights')
    m=Net(w)
    torch.nn.utils.vector_to_parameters(torch.from_numpy(a),m.parameters())
    return m.eval()

def tensor(x):
    return torch.from_numpy(np.ascontiguousarray(x,dtype=np.float32)).permute(0,3,1,2)
@torch.no_grad()
def predict(net,x):
    if not np.isfinite(x).all() or np.min(x)<0 or np.max(x)>1: raise ValueError('input')
    return net(tensor(x)).clip(0,1).permute(0,2,3,1).contiguous().numpy()

def export(m,path):
    b=encode(m)
    if path.exists() and path.read_bytes()!=b: raise FileExistsError(path)
    path.write_bytes(b)
    meta=dict(sha256=sha(b),format='LNG2-2',width=m.w,params=(len(b)-20)//4,
              color='linear Rec.709 [0,1]',layout='OIHW f32le',tensors={k:list(v.shape) for k,v in m.named_parameters()})
    path.with_suffix('.json').write_text(json.dumps(meta,indent=2)+'\n')
    return meta

def pilot(out):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
    from data.scenes import recipes,_render
    torch.manual_seed(391)
    torch.set_num_threads(1)
    r=np.random.default_rng(391)
    m=Net()
    opt=torch.optim.Adam(m.parameters(),lr=.003)
    def batch(split):
        ds=[_render(p) for p in recipes(split,True)]
        return [tensor(np.concatenate([d[k] for d in ds])) for k in ('x','t')]
    x,t=batch('train')
    v,u=batch('dev')
    start=time.monotonic()
    log=[]
    best=1
    for i in range(121):
        if i%20==0:
            with torch.no_grad():
                loss=(m(v).clamp(0,1)-u).abs().mean().item()
                log.append([i,loss])
                if loss<best: best,checkpoint,step=loss,encode(m),i
        if i==120: break
        a=r.integers(len(x),size=4)
        opt.zero_grad()
        ((m(x[a])-t[a]).square()+1e-6).sqrt().mean().backward()
        opt.step()
    meta=export(decode(checkpoint),out/'pilot.g2')
    return dict(model=meta,seconds=time.monotonic()-start,curve=log,chosen=step,last=sha(encode(m)),seed=391,
                raw=(v-u).abs().mean().item(),pixels=120*4*48**2,train_sha=sha(x.numpy().tobytes()),rss_kib=resource.getrusage(0).ru_maxrss)
if __name__=='__main__': print(json.dumps(pilot(Path('models')),indent=2))
