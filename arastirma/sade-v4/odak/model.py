"""CPU equations for Sade 3.00. Only the measured centre is available."""
import numpy as np

def smooth(lo,hi,v):
    t = np.clip((v-lo)/(hi-lo),0.,1.)
    return t*t*(3.-2.*t)

def pic(x,p,q,*,slot=0,gap=0.):
    p = np.clip(p,0.,1.)
    base = np.clip(q,0.,1.)
    a,b = p-x,base-p
    day = smooth(28/255.,64/255.,(x[...,0:1]+2*x[...,1:2]+x[...,2:3])*.25)
    # Linearize the first pass as a fractional change, limiting curvature at black.
    curve = np.minimum(a*a/np.maximum(x,6./255.),.5*abs(a))
    miss = b-(a+curve)
    t = miss*(255./2.)
    individual = t*t/(1.+t*t)
    joint = np.max(individual,axis=-1,keepdims=True)
    high = .625*b-.075*a-np.clip(.625*(b-a),-1.5/255.,1.5/255.)
    # Losing reprojection confidence changes the estimate, never the saved state.
    f = b if slot else a
    light = (np.clip(.55*f,-14/255.,14/255.)+.30*f+
             9.5*(1.-smooth(30/255.,60/255.,np.mean(x,-1,keepdims=True)))*np.clip(f,-18/255.,18/255.)**2)
    reach = np.minimum(14/255.,np.minimum(base,1.-base))
    def finish(d):
        v = d+day*(high-d)
        v = v+gap*(light-v)
        head = np.maximum(0.,np.where(v>0.,1.-base,base)-.60/255.)
        return base+np.sign(v)*np.minimum(abs(v),np.minimum(head,reach))
    # Interpolate between the local prediction and observed second pass.
    def correct(trust):
        return .3125*b-.0375*a-.875*trust*miss
    return dict(solo=finish(correct(individual)),union=finish(correct(joint)),
                secant=finish(.275*a+.125*curve-.625*miss/(1.+abs(t))))

def batch(t):
    x,p,q,_,slot,_,_,trust,_,_ = t
    if np.ndim(trust)==x.ndim-1:
        trust=trust[...,None]
    return pic(x,p,q,slot=slot,gap=1.-np.clip(trust,0.,1.))
