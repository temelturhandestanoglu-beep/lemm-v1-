"""Recover a phase-specific estimate and separate RGB from common temporal increments."""
from pathlib import Path
import runpy
import numpy as np

D=Path(__file__).resolve().parent
plan=runpy.run_path(str(D/'gapplan.py'))
W,PLAN=plan['W'],plan['PLAN']
prior=runpy.run_path(str(D/'nullmodel.py'))
plans=prior['plans']
smooth,limit,peak,basis=(prior['env'][k] for k in ('smooth','limit','peak','basis'))


def common(delta):
    return np.broadcast_to(delta.mean(-1,keepdims=True),delta.shape)


def estimate(x,f,weights):
    avg=x.mean(-1,keepdims=True)
    power=(f*f).sum(-1,keepdims=True)
    vectors=(f,abs(f),f*(avg/(avg+32./255.)),f*(power/(power+36./255.**2)))
    return sum(k*v for k,v in zip(weights,(u for v in vectors for u in (v,common(v))),strict=True))


def pic(x,p,q,*,slot=0,past=None,age=0.,gap=0.,raw=None,usable=True,change=-1.,**_):
    age,gap,change=(np.asarray(z,dtype=x.dtype) for z in (age,gap,change))
    p,q=np.clip(p,0.,1.),np.clip(q,0.,1.)
    a,b=p-x,q-p
    f=b if slot else a
    if raw is None:raw=f
    u=raw-(raw if past is None else past)
    curve=np.minimum(a*a/np.maximum(x,6./255.),.5*abs(a))
    v=b-a-curve if slot else a+curve-b
    valid=np.asarray(usable)&(np.asarray(gap)<1.)
    amplitude=smooth(.5/255.,2./255.,peak(u))*smooth(.5/255.,2./255.,peak(v))
    recovery=np.where(valid,(1.-np.clip(age,0.,1.))*amplitude,0.)
    centre=np.where(np.asarray(change)<0.,1.,smooth(.5/255.,3./255.,np.asarray(change)))
    gain=(1.0078125 if slot else 1.6328125)*recovery
    delta=(gain*centre)*np.clip(v,np.minimum(u,0.),np.maximum(u,0.))
    shifts=(delta,common(delta))
    terms=list(basis['features'](x,q-x,b-a))
    tone={k:sum(w*t for w,t in zip(plans[k]['weights'],terms,strict=True) if w)for k in W[slot]}
    missing={k:estimate(x,f,w) for k,w in W[slot].items()}
    out={}
    for name,(parent,project)in PLAN.items():
        z=tone[parent]+shifts[project]
        out[name]=q+limit(q,z+gap*(missing[parent]-z))
    return out


def batch(t):
    x,p,q,_,slot,_,past,trust,age,_=t
    def shape(v):return v[...,None] if np.ndim(v)==x.ndim-1 else v
    trust=shape(trust)
    return pic(x,p,q,slot=slot,past=past,age=shape(age),gap=1.-np.clip(trust,0.,1.),usable=trust>=.999)
