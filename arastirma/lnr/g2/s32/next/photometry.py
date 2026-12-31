"""Current-frame photometric classification by pooled opponent-color statistics."""
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from pathlib import Path
import radiance as r
from field import stage,probe
import train,fit2
from game.proof import codes,floats

def grid(n):
    return (np.arange(32)*2+1)*n//64

def tensor_grid(x):
    h,w=x.shape[2:]
    a,b=grid(h),grid(w)
    return x[:,:,a,:][:,:,:,b].permute(0,2,3,1).reshape(-1,1024,3)

class Meter(nn.Module):
    def __init__(self):
        super().__init__()
        self.proj=nn.Linear(6,16)
        self.meter=nn.Linear(16,1)
    def forward(self,x):
        l=(x*x.new_tensor(r.REC)).sum(-1,keepdim=True)
        u=torch.cat((x,(x-l)/(.06+l)),-1)
        return self.meter(self.proj(u).relu().mean(1))

def samples():
    def sample(x):
        q=tensor_grid(r.tensor(x))
        return torch.cat((q,tensor_grid(r.tensor(floats(codes(x))))))
    def data(files):
        return torch.cat([sample(fit2.npz(p)['x']) for p in files])
    def field(s):
        return torch.cat([sample(stage.sequence(s,i)['x']) for i in range(8)]+
            [sample(probe.pair(s,i,k)['x']) for i in range(8) for k in ('cue','decoy','hidden')])
    return {s:[data(sorted((root/s).glob('*.npz'))) for root in [train.RAY,train.LIGHT]]+[field(s)]
            for s in ('train','dev')}

def study(data,seed=391,steps=2000):
    torch.manual_seed(seed)
    m=Meter()
    opt=torch.optim.Adam(m.parameters(),lr=.012)
    log=[]
    for i in range(1,steps+1):
        opt.zero_grad()
        x=torch.cat([a[torch.randint(len(a),(n,))] for a,n in zip(data['train'],[16,12,8])])
        y=torch.arange(len(x))<16
        z=m(x[torch.arange(len(x))[:,None],torch.randint(1024,(len(x),256))]).flatten()
        loss=F.binary_cross_entropy_with_logits(z,y.float())
        loss.backward()
        opt.step()
        if i in (100,400,1000,steps):
            with torch.no_grad():
                def score(a):
                    q=m(a).flatten()
                    return np.round([float(q.mean()),float((q>0).float().mean()),float((q>2).float().mean()),float(q.min()),float(q.max())],5).tolist()
                row=dict(step=i,dev=[score(x) for x in data['dev']])
                print(row,flush=True)
                log.append(row)
    return m,log

if __name__=='__main__':
    m,log=study(samples())
    print('maximum',max(float(p.detach().abs().max()) for p in m.parameters()))
    torch.save(m.state_dict(),r.WORK/'meter.pt')
    train.record(r.WORK/'meter.json',log)
