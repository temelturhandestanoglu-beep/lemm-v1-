"""CPU diagnostic. Exact nearest integer opponent pair subject to reachable per-channel bytes."""
import numpy as np
from rgbprojection import bounds

def opp(x):
    return x[...,(0,2)]-x[...,1:2]

def encode(x):
    # Round to nearest, ties to even, at both stages.
    return np.rint(x.astype(np.float16).astype(np.float64)*255.).astype(np.int32)

def nearest(x):
    k=np.floor(x)
    return k.astype(np.int32)+((x-k)>=.5)

def joint(z,lo,hi,desired):
    # z is in code units. Solve the two chromatic residuals for a given green.
    a=np.max(lo[...,(0,2)]-desired,axis=-1)
    b=np.min(hi[...,(0,2)]-desired,axis=-1)
    low,high=lo[...,1],hi[...,1]
    left,right=np.clip(a,low,high),np.clip(b,low,high)
    # If both offsets fit, optimal green is the closest code to the common shift.
    target=(z.sum(-1)-desired.sum(-1))/3.
    pref=np.clip(target,left,right)
    # For incompatible offsets the two squared distances are minimized at the midpoint.
    g=np.where(a<=b,pref,np.clip(.5*(a+b),low,high))
    def pick(green):
        green=green.astype(np.int32)
        y=np.stack((green+desired[...,0],green,green+desired[...,1]),axis=-1)
        k=np.clip(y,lo,hi)
        return k,np.square(opp(k)-desired).sum(-1),np.square(k-z).sum(-1)
    p,u,v=pick(np.floor(g))
    q,i,j=pick(np.ceil(g))
    return np.where(((i<u)|((i==u)&(j<v)))[...,None],q,p)

def carry(z,k,a,b):
    t=np.clip(z,(k-.4375)/255.,(k+.4375)/255.)
    y=np.where(encode(z)==k,z,t)
    return np.clip(y,a,b)

def store(q,y):
    if q.dtype!=np.float64 or y.dtype!=np.float64:raise ValueError('FP64 diagnostic only')
    lo,hi=bounds(q)
    a,b=q+lo,q+hi
    assert np.all((a<=y)&(y<=b))
    u,v=encode(a),encode(b)
    k=joint(255.*y,u,v,nearest(opp(y)*255.))
    # An exact identity must remain an identity, even at an exact half-code tie.
    k=np.where(np.all(y==q,axis=-1,keepdims=True),encode(y),k)
    t=carry(y,k,a,b)
    assert np.all((a<=t)&(t<=b)) and np.array_equal(encode(t),k)
    return t,k
