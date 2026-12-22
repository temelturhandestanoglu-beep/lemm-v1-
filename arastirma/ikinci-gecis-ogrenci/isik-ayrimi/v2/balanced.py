"""Current display only. Causal use of the previous source, motion and age."""
import numpy as np
from gate import address,local_style,track
from motion import robust

def smooth(a,b,x):
    z=np.clip((x-a)/(b-a),0,1)
    return z*z*(3-2*z)

def vector(rgb):
    y=rgb@np.array([.2126,.7152,.0722],'f')
    return np.stack((y,rgb[...,0]-y,rgb[...,2]-y),-1)

def amplitude(rgb):
    return np.max(abs(rgb),axis=-1,keepdims=True)*255

def refine(x,mv,sade,age,local):
    out=sade.copy()
    previous=np.zeros_like(x[0])
    for t in range(1,len(x)):
        y,u,ok=address(mv[t])
        # The colour at the old address is kept for just one subsequent frame.
        previous=np.where((age[t]==1)[...,None],x[t-1,y,u],previous[y,u])
        idx=(age[t]>0)&(age[t]<=2)&ok
        if not idx.any():continue
        c=x[t,idx]
        base=sade[t,idx]
        change=local[t,idx]-base
        fresh=base-c
        d=vector(previous[idx]-c)
        d/=np.maximum(np.linalg.norm(d,axis=-1,keepdims=True),1e-5)
        def along(v):return (vector(v)*d).sum(-1,keepdims=True)*255
        signal=amplitude(fresh)
        # When the base response is weak, only allow corrections away from the old colour.
        mid=smooth(.02,.08,np.minimum(c.max(1,keepdims=True),1-c.min(1,keepdims=True)))
        guard=np.maximum(smooth(-.25,1.25,-along(change)),smooth(12.,36.,signal)*mid)
        quiet=np.maximum(smooth(1.5,5.,amplitude(change)),smooth(6.,12.,signal))
        transfer=change*guard*quiet
        # Saturated input, plausible drift toward the departed colour. Never shrink
        # a strong base style (>52 codes), and taper the response on the second frame.
        amount=smooth(.45,.70,np.ptp(c,axis=1,keepdims=True))*smooth(5.,18.,along(fresh))
        amount*=1-smooth(24.,52.,signal)
        amount*=np.where(age[t,idx][:,None]==1,.30,.195).astype('f')
        result=base+transfer-amount*(fresh+transfer)
        out[t,idx]=np.clip(result,0,1).astype('f2').astype('f')
    return out

def apply(x,mv,sade):
    hit,filtered=robust(x,mv)
    age=track(hit,filtered)
    local=local_style(x,filtered,sade,age)
    return refine(x,filtered,sade,age,local)
