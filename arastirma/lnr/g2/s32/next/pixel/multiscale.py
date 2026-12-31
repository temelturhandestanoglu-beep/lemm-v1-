"""Change the physical support of a frozen filter. All taps clamp to the closest texel."""
import inspect,contextnet,projection
import torch,json,numpy as np
import devstudy
from pnet import HERE,WORK,load,r
from train import record
from pbank import tag
from game.proof import codes,floats
from challenge import weights

def taps(near,wide):
    assert near in (1,2,3) and wide in (1,2,3)
    text=inspect.getsource(contextnet.stencil)
    assert text.count('def tap(dx,dy):return')==1
    text=text.replace('radius=30 if version>=9 else 18','radius=30*WIDE')
    text=text.replace('def tap(dx,dy):return','''def tap(dx,dy):
        step=NEAR_STEP if abs(dx)+abs(dy)==1 else WIDE
        dx*=step
        dy*=step
        return''')
    ns=dict(vars(contextnet),WIDE=wide,NEAR_STEP=near)
    exec(compile(text,'<dilation>','exec'),ns)
    g=dict(vars(projection),stencil=ns['stencil'])
    exec(compile(inspect.getsource(projection.features),'<projection>','exec'),g)
    return g['features']

@torch.no_grad()
def evaluate():
    torch.set_num_threads(1)
    variants={k:taps(*s) for k,s in [('base',(1,1)),('D3',(3,3)),('near1_far3',(1,3))]}
    names=['p07m','p17','p18']
    nets={k:load(weights(k)) for k in names}
    items=[]
    for domain,family,d in devstudy.scenes():
        # Full frames at two events from the same open panels, never relabelled as blind data.
        t=d['t'][1:3]
        pair=np.concatenate([d['x'][1:3],d['x0'][1:3]])
        stable=(abs(pair[:2]-pair[2:]).max(-1)==0)&(abs(t-d['t0'][1:3]).max(-1)==0)&~d['hud'][1:3]
        valid=~d['hud'][1:3]
        for signal in ['fp32','srgb8']:
            x=floats(codes(pair)) if signal=='srgb8' else pair
            row=dict(domain=domain,family=family,signal=signal,values={})
            for k,fn in variants.items():
                f=fn(r.tensor(x)).permute(0,2,3,1)
                for name,m in nets.items():
                    y=(x+m.parts(f)['delta'].numpy()).clip(0,1)
                    if signal=='srgb8':y=floats(codes(y))
                    e=abs(y[:2]-t).mean(-1)
                    row['values'][name+'-'+k]=dict(mae=float(e[valid].mean()),
                       tie=float(abs(y[:2]-y[2:])[stable].mean()) if stable.any() else None)
            items.append(row)
        print(family,flush=True)
    return dict(models={k:tag(weights(k)) for k in names},source=tag(HERE/'multiscale.py'),
                data=items,split='dev',ticks=[10,12],exam=False)
if __name__=='__main__':record(WORK/'multiscale.json',evaluate())
