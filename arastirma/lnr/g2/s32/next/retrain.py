"""Change lighting independently of the train geometry. No development or exam recipes."""
import inspect,types
import numpy as np
import torch
from pathlib import Path
import train
import scene2
import radiance as r
from contextnet import stencil
from train import digest,record,write

def lighting(index):
    # Same audited ray2 transport and shutter. Independent key angles and spectra.
    rng=np.random.default_rng([391,index,813])
    original=inspect.getsource(scene2.shading)
    lines=original.splitlines()
    assert 'angle = ' in lines[2] and 'color = ' in lines[6]
    lines[2]='    angle = DIRECTION'
    lines[6]='    color = SPECTRUM'
    env=dict(vars(scene2),DIRECTION=float((index+.5)*2*np.pi/16),
             SPECTRUM=rng.uniform(.69,1.,3))
    env['SPECTRUM']/=env['SPECTRUM'].max()
    exec(compile('\n'.join(lines),'<train illumination>','exec'),env)
    render=types.FunctionType(scene2.render.__code__,env)
    spec=scene2.recipes('train')[index]
    return render(spec)

def extraction(x):
    return stencil(torch.from_numpy(x).permute(0,3,1,2),5).permute(0,2,3,1)

def prepare():
    train.features=extraction
    groups,twins,dev=train.bank()
    rng=np.random.default_rng(319)
    rows=[]
    ts=[twins]
    for i in range(16):
        d=lighting(i)
        a,b,c,p=train.samples(d,rng,14000,i%3==1)
        rows.append((a,b,c))
        if p is not None:ts.append(p)
    groups.append(tuple(torch.cat(z) for z in zip(*rows)))
    return groups,tuple(torch.cat(z) for z in zip(*ts)),dev

def cache():
    path=r.WORK/'trainbank.pt'
    sig=r.WORK/'trainbank.json'
    key=[digest((r.HERE/f).read_bytes()) for f in ['contextnet.py','train.py','retrain.py','field/probe.py','field/stage.py']]
    import json
    if sig.exists():
        meta=json.loads(sig.read_bytes())
        if meta['key']==key and digest(path.read_bytes())==meta['digest']:
            return torch.load(path,weights_only=True,map_location='cpu')
    b=prepare()
    tmp=path.with_suffix('.tmp')
    torch.save(b,tmp)
    tmp.replace(path)
    record(sig,dict(key=key,digest=digest(path.read_bytes())))
    return b

def cast(m,bank):
    # Learn achromatic coefficients only where a physical occlusion cue exists.
    f,t,_=bank[0][3]
    q=f[:,25:]
    relevant=(q.max(1).values>.1)&((f[:,0]-t[:,0])>.03)
    a=q[relevant].double()
    target=(t[:,0]-f[:,0])[relevant].double()
    w=torch.linalg.lstsq(a,target).solution.float()
    with torch.no_grad():m.cast.weight.copy_(w)
    return dict(n=len(a),coef=w.tolist(),mae=float((a@w.double()-target).abs().mean()))

def fit(b,v,seed=391,steps=1800,trace=1.5,weights=(448,512,160,32,160,832),tag=None,stop=None,local=False):
    out=r.WORK/(tag or f'v{v}-{seed}')
    m=train.train(b,out,v,seed,steps,stop,trace,weights,local)
    if m is None:return
    details=cast(m,b)
    raw=r.encode(m)
    write(out/'calibrated.lnr',raw)
    record(out/'cast.json',dict(sha256=digest(raw),fit=details,script=digest(Path(__file__).read_bytes())))
    return m

if __name__=='__main__':
    b=cache()
    for v in (5,6,7,8):fit(b,v)
