"""Predict missing contributions in the original pair and preserve the current observation."""
from pathlib import Path
import runpy
import numpy as np
D=Path(__file__).resolve().parent
plan=runpy.run_path(str(D/'supportplan.py'))
W,VAR,PLAN=plan['W'],plan['VAR'],plan['PLAN']
basis=runpy.run_path(str(D/'bandbasis.py'))
weights=runpy.run_path(str(D/'nullplan.py'))['plans']['helium']['weights']
lib=runpy.run_path(str(D/'echomodel.py'))
smooth,limit=lib['smooth'],lib['limit']
bounds=runpy.run_path(str(D/'rgbprojection.py'))['bounds']


def estimate(x,f,slot):
    avg=x.mean(-1,keepdims=True)
    power=(f*f).sum(-1,keepdims=True)
    vectors=(f,abs(f),f*(avg/(avg+32./255.)),f*(power/(power+36./255.**2)))
    return sum(k*u for k,u in zip(W[slot],(z for y in vectors for z in (y,y.mean(-1,keepdims=True))),strict=True))


def correction(f,other,pred,gap,variance):
    step=gap*(pred-.6*f)
    if variance is None:return step
    a,b=variance
    resid=(other-(.6*gap)*f)-(1.-gap)*pred
    sq=(resid*resid).sum(-1,keepdims=True)
    noise=3.*(a+.25)/(255.*255.)+b*(f*f).sum(-1,keepdims=True)
    reject=((4.*gap)*(1.-gap))*(sq/(sq+noise))
    return step-reject*resid


def restore(x,p,q,slot,gap):
    a,b=p-x,q-p
    f,other=(b,a)if slot else (a,b)
    predictions={'identity':f,'learned':estimate(x,f,slot)}
    out={}
    for name,(how,robust) in PLAN.items():
        d=correction(f,other,predictions[how],gap,VAR[slot][how]if robust else None)
        d=np.clip(d,np.maximum(-p,-q),np.minimum(1.-p,1.-q))if slot else np.clip(d,-q,1.-q)
        out[name]=(p+d if slot else p,q+d)
    return out


def centre(x,u,v):
    terms=basis['features'](x,v-x,(v-u)-(u-x))
    return sum(k*z for k,z in zip(weights,terms,strict=True) if k)


def pic(x,p,q,*,slot=0,past=None,age=0.,gap=0.,raw=None,usable=True,change=-1.,**_):
    age,gap,change=(np.asarray(z,dtype=x.dtype)for z in (age,gap,change))
    p,q=np.clip(p,0.,1.),np.clip(q,0.,1.)
    a,b=p-x,q-p
    if raw is None:raw=b if slot else a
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
    lo,hi=bounds(q)
    def render(first,second):
        z=limit(q,(second-q)+centre(x,first,second))
        lower=(lo-z).max(-1,keepdims=True)
        upper=(hi-z).min(-1,keepdims=True)
        return q+limit(q,z+np.clip(shift,lower,upper))
    if not np.any(gap):
        # With no missing fraction all four increments are exactly zero.
        y=render(p,q)
        return {name:y.copy() for name in PLAN}
    return {name:render(*pair) for name,pair in restore(x,p,q,slot,gap).items()}


def batch(t):
    x,p,q,_,slot,_,past,trust,age,_=t
    def shape(v):return v[...,None] if np.ndim(v)==x.ndim-1 else v
    trust=shape(trust)
    return pic(x,p,q,slot=slot,past=past,age=shape(age),gap=1.-np.clip(trust,0.,1.),usable=trust>=.999)
