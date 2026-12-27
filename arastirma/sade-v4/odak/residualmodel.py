"""Fit the missing current response from the observed same-phase innovation."""
import runpy,json
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
base=runpy.run_path(str(D/'echomodel.py'))
norm,smooth,limit,coef=(base[k]for k in ('norm','smooth','limit','COEF'))
path=D/'evidence/residualweights.json'
W=json.loads(path.read_text())['weights'] if path.exists() else {}

def features(u,m):
    uu,mm=norm(u),norm(m)
    same=(u*m).sum(-1,keepdims=True)/(uu+mm+1./255.**2)
    supported=uu/(uu+1./255.**2)
    return (u,m*supported,u*same,m*same)
def settled(x,p,q):
    a,b=p-x,q-p
    level=(x[...,0:1]+2*x[...,1:2]+x[...,2:3])*.25
    day=smooth(24/255.,72/255.,level)
    noise=norm(b-a)/(12./255.**2+norm(a)+norm(b))
    u,v=a.mean(-1,keepdims=True),b.mean(-1,keepdims=True)
    return sum(s*(w*a+y*b+(h*u+k*v))
               for s,(w,h,y,k) in zip((1.,day,noise,day*noise),coef,strict=True))
def pic(x,p,q,*,slot=0,past=None,age=0.,gap=0.,raw=None,**_):
    p=np.clip(p,0.,1.)
    q=np.clip(q,0.,1.)
    a,b=p-x,q-p
    f=b if slot else a
    if raw is None:raw=f
    u=raw-(raw if past is None else past)
    z=features(u,b-a if slot else a-b)
    d=settled(x,p,q)
    light=np.clip(.55*f,-14/255.,14/255.)+.30*f+9.5*(1.-smooth(30/255.,60/255.,np.mean(x,-1,keepdims=True)))*np.clip(f,-18/255.,18/255.)**2
    out={}
    assert len(W)==4
    for name,weights in W.items():
        extra=sum(c*i+h*i.mean(-1,keepdims=True)for i,(c,h) in zip(z,weights[slot],strict=True))
        update=d+np.where(np.asarray(gap)>=1.,0.,(1.-np.clip(age,0.,1.))*extra)
        out[name]=q+limit(q,update+gap*(light-update))
    return out

def batch(t):
    x,p,q,_,slot,_,past,trust,age,_=t
    def shape(v):return v[...,None] if np.ndim(v)==x.ndim-1 else v
    return pic(x,p,q,slot=slot,past=past,age=shape(age),gap=1.-np.clip(shape(trust),0.,1.))
