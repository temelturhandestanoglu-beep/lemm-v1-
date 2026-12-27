"""Independent 3.00 response. Distinguish renewed centre, uncertain centre and diffuse light."""
import numpy as np
from pathlib import Path
import json,runpy
D=Path(__file__).resolve().parent
terms=runpy.run_path(str(D/'jointfit.py'))['features']
W=json.loads((D/'evidence/jointweights.json').read_text())['weights']
echo=runpy.run_path(str(D/'echomodel.py'))
smooth,limit=(echo[k]for k in ('smooth','limit'))
def peak(v):return np.max(abs(v),-1,keepdims=True)
def pic(x,p,q,*,slot=0,past=None,age=0.,gap=0.,raw=None,usable=True,change=-1.,**_):
    p=np.clip(p,0.,1.)
    q=np.clip(q,0.,1.)
    a,b=p-x,q-p
    f=b if slot else a
    if raw is None:raw=f
    u=raw-(raw if past is None else past)
    curve=np.minimum(a*a/np.maximum(x,6./255.),.5*abs(a))
    v=b-a-curve if slot else a+curve-b
    signed=np.clip((u*v).sum(-1,keepdims=True)/((v*v).sum(-1,keepdims=True)+.25/255.**2),0.,1.)
    valid=np.asarray(usable)&(np.asarray(gap)<1.)
    amplitude=smooth(.5/255.,2./255.,peak(u))*smooth(.5/255.,2./255.,peak(v))
    recovery=np.where(valid,(1.-np.clip(age,0.,1.))*amplitude,0.)
    centre=np.where(np.asarray(change)<0.,1.,smooth(.5/255.,3./255.,np.asarray(change)))
    k=1.0078125 if slot else 1.6328125
    gain=k*recovery
    scaled={'plane':gain*v,'facet':(gain*centre)*v,
            'rivet':(gain*centre*signed)*v,
            'relief':(gain*centre)*np.clip(v,np.minimum(u,0.),np.maximum(u,0.))}
    light=np.clip(.55*f,-14/255.,14/255.)+.30*f+9.5*(1.-smooth(30/255.,60/255.,np.mean(x,-1,keepdims=True)))*np.clip(f,-18/255.,18/255.)**2
    features=terms(x,p,q)
    result={}
    for name,values in W.items():
        z=sum(w*t for w,t in zip(values['weights'],features,strict=True)if w)+scaled[name]
        result[name]=q+limit(q,z+gap*(light-z))
    return result
def batch(t):
    # This older ten-input fixture has no previous raw centre.
    x,p,q,_,slot,_,past,trust,age,_=t
    def shape(v):return v[...,None]if np.ndim(v)==x.ndim-1 else v
    trust=shape(trust)
    return pic(x,p,q,slot=slot,past=past,age=shape(age),gap=1.-np.clip(trust,0.,1.),usable=trust>=.999)
