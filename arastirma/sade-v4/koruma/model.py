"""Reduced display calculation. Proxy RGB. 'age' stands for the effective cached age."""
import numpy as np

def smooth(a,b,v):
    f=np.clip((v-a)/(b-a),0.,1.)
    return f*f*(3.-2.*f)
def star(arr):
    t=np.pad(arr,[(1,1),(1,1)]+[(0,0)]*(arr.ndim-2),mode='edge')
    return (t[1:-1,:-2],t[1:-1,2:],t[:-2,1:-1],t[2:,1:-1])
def largest(arr):
    return np.maximum.reduce((arr,*star(arr)))
def pieces(x,a,b,u,slot,other,own,trust,age,mv):
    fresh=(a-x if slot==0 else b-a)
    q=other if slot==0 else fresh
    s=np.sign(u)
    z=.25*sum(star(np.clip(.5*q,-.0195,.0195)))
    raw=np.clip(.84*s*np.clip(s*z,0,1.5*np.abs(u))-.46*u,-2/255,2/255)
    # Unknown trust due to non-finite vectors means no extra contribution.
    h,w=age.shape
    yy,xx=np.ogrid[:h,:w]
    px=xx+.5+mv[:,:,0];py=yy+.5+mv[:,:,1]
    ok=(px>=0)&(px<w)&(py>=0)&(py<h)
    danger=largest(np.maximum(1.-trust,age))
    risk=np.where(ok,1.-smooth(.015,.32,danger),0.)
    change=largest(np.max(abs(fresh-own),axis=2))
    speed=np.hypot(mv[:,:,0],mv[:,:,1])
    calm=np.where(ok,(1.-smooth(.125,.625,speed))*(1.-smooth(1./255.,5./255.,change)),0.)
    return raw,risk,calm
def all_four(*args):
    raw,r,c=pieces(*args)
    v3=args[2]+args[3]
    return [v3]+[np.clip(v3+raw*gate[...,None],0.,1.) for gate in (np.ones_like(r),r,c,r*c)]
def risk(*args):return all_four(*args)[2]
def calm(*args):return all_four(*args)[3]
def both(*args):return all_four(*args)[4]

def raw(*args):return all_four(*args)[1]
def follow(args,mode):
    # In this reduced calculation there is no internal g_new. A hard age reset
    # approximates the center veto, blend uses fresh/own disagreement only.
    x,a,b,u,slot,other,own,trust,age,mv=args
    d=pieces(*args)[0]
    fresh=a-x if slot==0 else b-a
    if mode=='center': w=((age==0)&(trust==1)).astype(float)
    else:w=1.-smooth(1/255.,5/255.,largest(np.max(abs(fresh-own),axis=2)))
    fallback=np.clip(.38*u,-2/255,2/255)
    delta=fallback*(1.-w[...,None])+d*w[...,None]
    return np.clip(b+u+delta,0.,1.)
def center(*args):return follow(args,'center')
def blend(*args):return follow(args,'blend')
