"""Diagnostic only. Distinguish architectural size from sensitivity on finite inputs."""
import json
from pathlib import Path
import numpy as np
import torch
import fast,spatial

BASE=Path(__file__).resolve().parent

def probe(name):
    torch.manual_seed(2027)
    module=fast if name=='fast' else spatial
    data=(BASE/'models'/(name+'.g2')).read_bytes()
    m=module.decode(data)
    rng=np.random.default_rng(2027)
    examples=[]
    for top in (.01,.1,1.):
        examples.append(rng.random((4,3,43,61),dtype='f')*top)
    examples.append(rng.integers(0,2,(4,3,43,61)).astype('f'))
    examples.append(np.broadcast_to(np.linspace(0,1,61,dtype='f'),(4,3,43,61)).copy())
    examples.append(rng.random((4,3,1,1),dtype='f')*np.ones((4,3,43,61),dtype='f'))
    seen={k:torch.zeros_like(p,dtype=torch.bool) for k,p in m.named_parameters()}
    outputs=[]
    for a in examples:
        m.zero_grad(set_to_none=True)
        y=m(torch.tensor(a)).clamp(0,1)
        outputs.append(y.detach())
        direction=torch.tensor(rng.standard_normal(y.shape,dtype='f'))
        (y*direction).sum().backward()
        for key,p in m.named_parameters():
            if p.grad is None or not torch.isfinite(p.grad).all():raise ValueError('missing derivative')
            seen[key]|=p.grad!=0
    result={}
    for name,p in m.named_parameters():
        other=module.decode(data)
        with torch.no_grad():
            weight=dict(other.named_parameters())[name]
            weight.add_(torch.tensor(rng.standard_normal(weight.shape,dtype='f'))*.01)
            delta=max(float(abs(other(torch.tensor(x)).clamp(0,1)-out).max()) for x,out in zip(examples,outputs))
        if delta<=0:raise ValueError('unused tensor')
        result[name]=dict(numel=p.numel(),observed=int(seen[name].sum()),max_change=delta)
    return dict(sha256=spatial.sha(data),parameters=sum(v['numel'] for v in result.values()),
                observed=sum(v['observed'] for v in result.values()),tensors=result)

if __name__=='__main__':
    torch.set_num_threads(1)
    print(json.dumps({name:probe(name) for name in ('fast','s32','s16','s8','pilot')},indent=2))
