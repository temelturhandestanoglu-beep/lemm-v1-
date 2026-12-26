"""CPU equations for Sade 3.00. Only the measured centre is available."""
import json
from pathlib import Path
import numpy as np

WEIGHTS=json.loads((Path(__file__).resolve().parent/'evidence/gradweights.json').read_text())


def smooth(lo,hi,v):
    t = np.clip((v-lo)/(hi-lo),0.,1.)
    return t*t*(3.-2.*t)

def pic(x,p,q,*,slot=0,gap=0.):
    p = np.clip(p,0.,1.)
    base = np.clip(q,0.,1.)
    a,b = p-x,base-p
    day=smooth(24/255.,72/255.,(x[...,0:1]+2*x[...,1:2]+x[...,2:3])*.25)
    noise=((b-a)**2).sum(-1,keepdims=True)/(12./255.**2+(a*a+b*b).sum(-1,keepdims=True))
    ma,mb=a.mean(-1,keepdims=True),b.mean(-1,keepdims=True)
    # Losing reprojection confidence changes the estimate, never the saved state.
    f = b if slot else a
    light = (np.clip(.55*f,-14/255.,14/255.)+.30*f+
             9.5*(1.-smooth(30/255.,60/255.,np.mean(x,-1,keepdims=True)))*np.clip(f,-18/255.,18/255.)**2)
    reach = np.minimum(14/255.,np.minimum(base,1.-base))
    grad=0.
    for gain,(p0,p1,p2,p3) in zip((1.,day,noise,day*noise),WEIGHTS['grad']["coef"],strict=True):
        grad=grad+gain*(p0*a+p2*b+(p1*ma+p3*mb))
    curve=np.minimum(a*a/np.maximum(x,6/255.),.5*abs(a))
    err=a+.4*curve-b
    # Preserve the original RGB. Confidence applies to the estimated change only.
    colour=smooth(12/255.,24/255.,np.ptp(x,-1,keepdims=True))
    luma=smooth(28/255.,52/255.,(x[...,0:1]+2*x[...,1:2]+x[...,2:3])*.25)
    blend=np.maximum(colour,luma)
    out={}
    for name,k in (("arc",.5),("bow",.625),("span",.75),("impulse",None)):
        if k is None:
            u=np.clip(err,-1.5/255.,1.5/255.)
            d=.5*u-.25*u.mean(-1,keepdims=True)
        else:
            d=.275*a+k*np.clip(err,-3/255.,3/255.)
            update=a+b+d
            d=d-.4375*(update-update.mean(-1,keepdims=True))
        v=d+blend*(grad-d)
        v=v+gap*(light-v)
        head=np.maximum(0.,np.where(v>0.,1.-base,base)-.60/255.)
        out[name]=base+np.sign(v)*np.minimum(abs(v),np.minimum(head,reach))
    return out

def batch(t):
    x,p,q,_,slot,_,_,trust,_,_ = t
    if np.ndim(trust)==x.ndim-1:
        trust=trust[...,None]
    return pic(x,p,q,slot=slot,gap=1.-np.clip(trust,0.,1.))
