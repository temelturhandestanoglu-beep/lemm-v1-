"""Transport the local response when its two measured displacement vectors agree."""
from pathlib import Path
import json
import runpy
import numpy as np

D=Path(__file__).resolve().parent
terms=runpy.run_path(str(D/'tonaltrain.py'))['features']
lib=runpy.run_path(str(D/'echomodel.py'))
smooth,limit=lib['smooth'],lib['limit']
trials=json.loads((D/'evidence/agreementfit.json').read_text())['trials']['meet']
groups={'drift':('drift','initial'),'traverse':('transport','initial'),
        'axial':('axial','initial'),'margin':('drift','reserve')}
plans={n:trials[key][mode][-1] for n,(key,mode) in groups.items()}
assert all(row['passed'] for row in plans.values())


def peak(v):
    return np.max(abs(v),-1,keepdims=True)


def predict(x,a,b):
    dot=lambda u,v:(u*v).sum(-1,keepdims=True)
    aa,bb=dot(a,a),dot(b,b)
    turn=b-a
    lum=(x@np.array([.25,.5,.25],dtype=x.dtype))[...,None]
    corr=1.-np.minimum(1.,dot(turn,turn)/(aa+bb+(1./255.)**2))
    support=(1.-smooth(18./255.,72./255.,lum))*(1.-smooth(3./255.,14./255.,np.sqrt(.5*(aa+bb))))
    eps=(2./255.)**2
    delta=np.clip(dot(a,b)/(aa+eps),0.,1.5)*turn
    sec=b+delta*np.minimum(1.,.5*np.sqrt(bb/(dot(delta,delta)+eps)))
    axial=b*(1.+np.clip(dot(a,turn)/(aa+eps),-.5,.5))
    return corr*support,dict(drift=b,traverse=sec,axial=axial,margin=b)


def pic(x,p,q,*,slot=0,past=None,age=0.,gap=0.,raw=None,usable=True,change=-1.,**_):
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
    light=(np.clip(.55*f,-14/255.,14/255.)+.30*f+
           9.5*(1.-smooth(30/255.,60/255.,np.mean(x,-1,keepdims=True)))*np.clip(f,-18/255.,18/255.)**2)
    features=list(terms(x,p,q))
    g,local=predict(x,a,b)
    out={}
    for name,row in plans.items():
        tone=sum(k*t for k,t in zip(row['weights'],features,strict=True) if k)
        z=(1.-g)*tone+g*local[name]+delta
        out[name]=q+limit(q,z+gap*(light-z))
    return out


def batch(t):
    x,p,q,_,slot,_,past,trust,age,_=t
    def shape(v):return v[...,None] if np.ndim(v)==x.ndim-1 else v
    trust=shape(trust)
    return pic(x,p,q,slot=slot,past=past,age=shape(age),gap=1.-np.clip(trust,0.,1.),usable=trust>=.999)
