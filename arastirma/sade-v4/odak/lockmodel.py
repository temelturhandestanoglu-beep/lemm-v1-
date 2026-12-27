"""Separate the colour direction from the repaired brightness before the legal-range projection."""
import runpy
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
ops=runpy.run_path(str(D/'lockops.py'))
plan=runpy.run_path(str(D/'lockplan.py'))
PLAN,W=plan['PLAN'],plan['W']
old=runpy.run_path(str(D/'supportmodel.py'))
smooth=old['smooth']

def centres(x,p,q):
    # FP32 follows the addition order of the shader for every enabled term.
    terms=list(old['basis']['features'](x,q-x,(q-p)-(p-x)))
    return {mode:sum(w*f for w,f in zip(row,terms,strict=True)if w)for mode,row in W.items()}

def pic(x,p,q,*,slot=0,past=None,age=0.,gap=0.,raw=None,usable=True,change=-1.,**_):
    age,gap,change=(np.asarray(z,dtype=x.dtype)for z in (age,gap,change))
    p,q=np.clip(p,0.,1.),np.clip(q,0.,1.)
    a,b=p-x,q-p
    f,r=(b,a)if slot else (a,b)
    if raw is None:raw=f
    u=raw-(raw if past is None else past)
    curve=np.minimum(a*a/np.maximum(x,6./255.),.5*abs(a))
    v=b-a-curve if slot else a+curve-b
    peak=lambda z:np.max(abs(z),axis=-1,keepdims=True)
    amplitude=smooth(.5/255.,2./255.,peak(u))*smooth(.5/255.,2./255.,peak(v))
    recovery=np.where(np.asarray(usable)&(gap<1.),(1.-np.clip(age,0.,1.))*amplitude,0.)
    local=np.where(change<0.,1.,smooth(.5/255.,3./255.,change))
    gain=(1.0078125 if slot else 1.6328125)*recovery
    delta=(gain*local)*np.clip(v,np.minimum(u,0.),np.maximum(u,0.))
    shift=(1.-gap)*delta.mean(-1,keepdims=True)
    fixed=centres(x,p,q)
    lo,hi=ops['bounds'](q)
    if np.any(gap):
        step=old['correction'](f,r,f,gap,old['VAR'][slot]['identity'])
        step=np.clip(step,np.maximum(-p,-q),np.minimum(1.-p,1.-q))if slot else np.clip(step,-q,1.-q)
        h=q+step
        transported=centres(x,p+step if slot else p,h)
        for key,d in fixed.items():
            wanted=np.clip((h-q)+transported[key],lo,hi)
            fixed[key]=d+np.where(gap>0.,(wanted-d).mean(-1,keepdims=True),0.)
    projected={k:ops['protect'](q,v+shift)for k,v in fixed.items()}
    return {n:q+(ops['safety'](q,projected[k])if guard else projected[k])
            for n,(k,guard) in PLAN.items()}

def batch(t):
    x,p,q,_,slot,_,past,trust,age,_=t
    def shape(v):return v[...,None] if np.ndim(v)==x.ndim-1 else v
    trust=shape(trust)
    return pic(x,p,q,slot=slot,past=past,age=shape(age),gap=1.-np.clip(trust,0.,1.),usable=trust>=.999)
