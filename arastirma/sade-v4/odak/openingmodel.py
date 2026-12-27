"""Reconstruct one missing phase from this frame, without requiring a valid prior."""
from pathlib import Path
import numpy as np
import runpy
D=Path(__file__).resolve().parent
r=runpy.run_path(str(D/'residualmodel.py'))
norm,smooth,settled,limit=(r[k]for k in ('norm','smooth','settled','limit'))

def pic(x,p,q,*,slot=0,past=None,age=0.,gap=0.,raw=None,usable=True,**_):
    p=np.clip(p,0.,1.)
    q=np.clip(q,0.,1.)
    a,b=p-x,q-p
    f=b if slot else a
    if raw is None:raw=f
    u=raw-(raw if past is None else past)
    d=settled(x,p,q)
    curve=np.minimum(a*a/np.maximum(x,6./255.),.5*abs(a))
    v=b-a-curve if slot else a+curve-b
    uu,vv=norm(u),norm(v)
    support=uu/(uu+1./255.**2)
    agree=np.maximum(0.,vv-(.5/255.)**2)/(vv+1./255.**2)
    k=1.0078125 if slot else 1.6328125
    weight=support*agree
    t=np.clip(age,0.,1.)
    h=np.where(usable,(1.-t)*(k*weight*weight*v),0.)
    light=np.clip(.55*f,-14/255.,14/255.)+.30*f+9.5*(1.-smooth(30/255.,60/255.,np.mean(x,-1,keepdims=True)))*np.clip(f,-18/255.,18/255.)**2
    def put(extra):
        z=d+np.where(np.asarray(gap)>=1.,0.,h+t*extra)
        return q+limit(q,z+gap*(light-z))
    axial=f*(v*f).sum(-1,keepdims=True)/(norm(f)+1./255.**2)
    correction=k*v
    constrained=np.clip(correction,-abs(f),abs(f))
    first=np.clip(p+v,0.,1.) if slot else p
    second=np.clip(first+(b if slot else b+v),0.,1.)
    target=second-q+(settled(x,first,second)-d)
    return dict(joint=put(correction),radial=put(k*axial),
                collar=put(constrained),rebuild=put(target))

def batch(t):
    x,p,q,_,slot,_,past,trust,age,_=t
    def shape(v):return v[...,None] if np.ndim(v)==x.ndim-1 else v
    return pic(x,p,q,slot=slot,past=past,age=shape(age),gap=1.-np.clip(shape(trust),0.,1.))
