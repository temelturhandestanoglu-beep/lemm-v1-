"""A single reconstruction before nonlinear colour processing, with a bounded common shift."""
from pathlib import Path
import runpy
import numpy as np

D=Path(__file__).resolve().parent
plan=runpy.run_path(str(D/'spectrumplan.py'))
W,PLAN=plan['W'],plan['PLAN']
basis=runpy.run_path(str(D/'spectrumbasis.py'))
lib=runpy.run_path(str(D/'echomodel.py'))
smooth,limit=lib['smooth'],lib['limit']
bounds=runpy.run_path(str(D/'rgbprojection.py'))['bounds']


def pic(x,p,q,*,slot=0,past=None,age=0.,gap=0.,raw=None,usable=True,change=-1.,**_):
    age,gap,change=(np.asarray(z,dtype=x.dtype)for z in (age,gap,change))
    p,q=np.clip(p,0.,1.),np.clip(q,0.,1.)
    a,b=p-x,q-p
    f=b if slot else a
    if raw is None:raw=f
    u=raw-(raw if past is None else past)
    curve=np.minimum(a*a/np.maximum(x,6./255.),.5*abs(a))
    v=b-a-curve if slot else a+curve-b
    valid=np.asarray(usable)&(gap<1.)
    peak=lambda t:np.max(abs(t),axis=-1,keepdims=True)
    amplitude=smooth(.5/255.,2./255.,peak(u))*smooth(.5/255.,2./255.,peak(v))
    recovery=np.where(valid,(1.-np.clip(age,0.,1.))*amplitude,0.)
    centre=np.where(change<0.,1.,smooth(.5/255.,3./255.,change))
    gain=(1.0078125 if slot else 1.6328125)*recovery
    delta=(gain*centre)*np.clip(v,np.minimum(u,0.),np.maximum(u,0.))
    shift=(1.-gap)*delta.mean(-1,keepdims=True)
    j=np.clip(x+f,0.,1.)
    p1=(1.-gap)*p+gap*j
    q1=(1.-gap)*q+gap*np.clip(j+f,0.,1.)
    terms=basis['signals'](x,p1,q1)
    tone={k:(q1-q)+basis['predict'](terms,w)for k,w in W.items()}
    lo,hi=bounds(q)
    out={}
    for n,(k,guard) in PLAN.items():
        d=tone[k]
        if guard:
            z=limit(q,d)
            low=(lo-z).max(-1,keepdims=True)
            high=(hi-z).min(-1,keepdims=True)
            d=z+np.clip(shift,low,high)
        else:d=d+shift
        out[n]=q+limit(q,d)
    return out


def batch(t):
    x,p,q,_,slot,_,past,trust,age,_=t
    def shape(v):return v[...,None] if np.ndim(v)==x.ndim-1 else v
    trust=shape(trust)
    return pic(x,p,q,slot=slot,past=past,age=shape(age),gap=1.-np.clip(trust,0.,1.),usable=trust>=.999)
