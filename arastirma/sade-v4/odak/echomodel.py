"""Echo. A finite difference of the complete third-pass estimator at the same pixel."""
import json
import numpy as np
from pathlib import Path
D=Path(__file__).resolve().parent
def get(file,name):return np.array(json.loads((D/'evidence'/file).read_text())[name]['coef'])
COEF=(13*get('gradweights.json','grad')+3*get('weights.json','ratio'))/16.
EPS=(.015625/255.)**2
def smooth(a,b,z):
    t=np.clip((z-a)/(b-a),0.,1.)
    return t*t*(3.-2.*t)
def norm(v):return (v*v).sum(-1,keepdims=True)
def support(d,f,e):
    return np.minimum(norm(f)/(e+EPS),1.)*smooth(.125,.75,(d*f).sum(-1,keepdims=True)/np.maximum(norm(d),EPS))
def limit(q,d):
    cap=np.minimum(np.minimum(q,1.-q),14./255.)
    room=np.maximum(np.where(d>0,1.-q,q)-.60/255.,0.)
    return np.sign(d)*np.minimum(abs(d),np.minimum(room,cap))

def pic(x,p,q,*,slot=0,past=None,age=0.,gap=0.,mv=None,field=None,energy=None,raw=None):
    p=np.clip(p,0.,1.)
    q=np.clip(q,0.,1.)
    a,b=p-x,q-p
    f=b if slot else a
    if raw is None:raw=f
    delta=raw-(raw if past is None else past)
    if field is None:field=np.zeros_like(x)
    if energy is None:energy=norm(field)
    if mv is None:mv=np.zeros((*x.shape[:-1],2))
    shift=np.max(abs(mv),-1,keepdims=True)
    stop=1.-smooth(.05,.5,np.where(np.isfinite(shift),shift,1.))
    l=(x[...,0:1]+2*x[...,1:2]+x[...,2:3])*.25
    day=smooth(24/255.,72/255.,l)
    def settled(i,j):
        noise=norm(j-i)/(12./255.**2+norm(i)+norm(j))
        u,v=i.mean(-1,keepdims=True),j.mean(-1,keepdims=True)
        return sum(s*(w*i+y*j+(h*u+k*v))
                   for s,(w,h,y,k) in zip((1.,day,noise,day*noise),COEF,strict=True))
    d=settled(a,b)
    old_p=np.clip(p-(0. if slot else delta),0.,1.)
    old_q=np.clip(old_p+b-(delta if slot else 0.),0.,1.)
    old=old_q+limit(old_q,settled(old_p-x,old_q-old_p))
    diff=q+limit(q,d)-old
    hue=diff-diff.mean(-1,keepdims=True)
    def excess(v,r):
        return v*(1.-np.minimum(1.,(r/255.)/np.maximum(np.max(abs(v),-1,keepdims=True),1.e-7)))
    width=support(delta,field,energy)
    ready=(1.-np.clip(age,0.,1.))*(1.-np.clip(gap,0.,1.))*stop*(1.-day)
    quiet=ready*(1.-width)
    light=np.clip(.55*f,-14/255.,14/255.)+.30*f+9.5*(1.-smooth(30/255.,60/255.,np.mean(x,-1,keepdims=True)))*np.clip(f,-18/255.,18/255.)**2
    # Lead moves only the stale component towards the refreshed estimate where
    # the two observations agree on the direction of its error.
    miss=(b-a if slot else a-b)
    lead=np.clip(miss,np.minimum(delta,0.),np.maximum(delta,0.))
    def put(extra):
        z=d+extra
        return q+limit(q,z+gap*(light-z))
    return dict(bridge=put(0.), chord=put(-quiet*excess(hue,.25)),
        slew=put(-quiet*excess(diff,.50)),
        lead=put(ready*(.75*lead-.5*(1.-width)*excess(hue,.25))))

def batch(t):
    x,p,q,_,slot,_,past,trust,age,mv=t
    def shape(v):return v[...,None] if np.ndim(v)==x.ndim-1 else v
    delta=(q-p if slot else p-x)-past
    z=np.pad(delta,((4,4),(4,4),(0,0)),mode='edge')
    points=(z[:-8,:-8],z[8:,:-8],z[:-8,8:],z[8:,8:])
    return pic(x,p,q,slot=slot,past=past,age=shape(age),gap=1.-np.clip(shape(trust),0.,1.),mv=mv,
               field=.25*sum(points),energy=.25*sum(map(norm,points)))
