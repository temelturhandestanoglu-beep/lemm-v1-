"""LNG3 version 13. Two 24-unit experts share an image-level radiometric estimate."""
import torch
from torch import nn
import radiance as r
from contextnet import Context,stencil
from photometry import Meter,tensor_grid

class Adaptive(nn.Module):
    version=13
    w=48
    def __init__(self):
        super().__init__()
        self.direct=Context(12)
        self.film=Context(12)
        self.measure=Meter()
    def weight(self,x):
        return (.5+self.measure(tensor_grid(x))).clamp(0,1)
    def layers(self,x,gate=None):
        if gate is None:gate=self.weight(x)
        f=stencil(x,9).permute(0,2,3,1)
        a,b,c=self.direct.predict(f)
        u,v,z=self.film.predict(f)
        y=z+(c-z)*gate[:,None,None,:]
        return tuple(t.permute(0,3,1,2) for t in (torch.cat((a,u),-1),torch.cat((b,v),-1),y))
    def forward(self,x):
        return x+self.layers(x)[-1]

def combine():
    from train import write,digest,record
    from distribution import bank
    import retrain
    m=Adaptive()
    wp=r.WORK
    state=torch.load(wp/'expert-391/experts.pt',weights_only=True)
    for prefix,part in [('0.',m.direct),('1.',m.film)]:
        part.load_state_dict({k[2:]:t for k,t in state.items() if k.startswith(prefix)})
    m.measure.load_state_dict(torch.load(wp/'meter.pt',weights_only=True))
    # Homogeneity of ReLU. Redistribute positive scales into the next layer.
    with torch.no_grad():
        l=m.measure.proj
        a=(l.weight.abs().amax(1).maximum(l.bias.abs())/7.99).clamp(min=1)
        l.weight.div_(a[:,None])
        l.bias.div_(a)
        m.measure.meter.weight.mul_(a/4)
        m.measure.meter.bias.div_(4)
        print([(k,float(p.abs().max())) for k,p in m.named_parameters() if p.abs().max()>7.99])
    data=bank()
    for part in (m.direct,m.film):retrain.cast(part,data)
    raw=r.encode(m)
    write(wp/'a13.lnr',raw)
    record(wp/'a13.json',dict(model=digest(raw),parts=[digest((wp/k).read_bytes()) for k in ('meter.pt','expert-391/experts.pt')]))
if __name__=='__main__':combine()
