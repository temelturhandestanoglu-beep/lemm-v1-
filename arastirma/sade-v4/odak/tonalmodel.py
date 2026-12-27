"""Four colour hypotheses with the same channel-wise temporal innovation."""
import json
from pathlib import Path
import runpy
import numpy as np

D = Path(__file__).resolve().parent
load = lambda key: json.loads((D/'evidence'/(key+'.json')).read_text())
joint = runpy.run_path(str(D/'jointmodel.py'))
smooth,limit,peak = (joint[k] for k in ('smooth','limit','peak'))
terms = runpy.run_path(str(D/'tonaltrain.py'))['features']
base = joint['W']['relief']['weights']
direct = load('tonalfit')['runs']
anchor = load('tonalanchor')['runs']
plans = dict(timbre=direct['expanded'][-1],ochre=direct['compact'][-1],
             vellum=anchor['value']['attempts'][-1],agate=anchor['edit']['attempts'][-1])
assert all(row['passed'] for row in plans.values())
W = {n:r['weights'] for n,r in plans.items()}


def response(features,w):
    return sum(k*t for k,t in zip(w,features,strict=True) if k)


def pic(x,p,q,*,slot=0,past=None,age=0.,gap=0.,raw=None,usable=True,change=-1.,**_):
    p,q = np.clip(p,0.,1.),np.clip(q,0.,1.)
    a,b = p-x,q-p
    f = b if slot else a
    if raw is None:raw=f
    u = raw-(raw if past is None else past)
    curve = np.minimum(a*a/np.maximum(x,6./255.),.5*abs(a))
    v = b-a-curve if slot else a+curve-b
    valid = np.asarray(usable)&(np.asarray(gap)<1.)
    amplitude = smooth(.5/255.,2./255.,peak(u))*smooth(.5/255.,2./255.,peak(v))
    recovery = np.where(valid,(1.-np.clip(age,0.,1.))*amplitude,0.)
    centre = np.where(np.asarray(change)<0.,1.,smooth(.5/255.,3./255.,np.asarray(change)))
    gain = (1.0078125 if slot else 1.6328125)*recovery
    delta = (gain*centre)*np.clip(v,np.minimum(u,0.),np.maximum(u,0.))
    light = (np.clip(.55*f,-14/255.,14/255.)+.30*f+
             9.5*(1.-smooth(30/255.,60/255.,np.mean(x,-1,keepdims=True)))*np.clip(f,-18/255.,18/255.)**2)
    features = list(terms(x,p,q))
    start = response(joint['terms'](x,p,q),base)
    day = smooth(24./255.,72./255.,(x@np.array([.25,.5,.25],dtype=x.dtype))[...,None])
    edit = smooth(0.,16./255.,peak(q-x))
    out = {}
    for name,w in W.items():
        z = response(features,w)
        if name=='vellum':z=start+day*z
        if name=='agate':z=start+edit*z
        z = z+delta
        out[name] = q+limit(q,z+gap*(light-z))
    return out


def batch(t):
    x,p,q,_,slot,_,past,trust,age,_ = t
    def shape(v):return v[...,None] if np.ndim(v)==x.ndim-1 else v
    trust = shape(trust)
    return pic(x,p,q,slot=slot,past=past,age=shape(age),gap=1.-np.clip(trust,0.,1.),usable=trust>=.999)
