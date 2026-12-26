"""Independent CPU implementations of the centre-only and spatial variants at 3.00."""
from pathlib import Path
import json,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'omuz'))
from candidates import smooth, peak, grey, around, mix
sys.path.pop(0)
C=np.array(json.loads((D/'evidence/fit.json').read_text())['rounded'])
J=json.loads((D/'evidence/joint.json').read_text())['models']
def chrom(z):return z-grey(z)
L=np.array([.2126,.7152,.0722])
def support(x):
    l=x@L
    k=[np.abs(np.roll(l,u,j)-l)for j in (0,1) for u in (1,-1)]
    return np.partition(np.stack(k),1,axis=0)[1,...,None]
def pic(x,p,q,n,m,slot=0,age=0.,gap=0.,past=None,diagnose=False,raw_now=None,mv=None,second=None):
    base=np.clip(q,0.,1.)
    a=np.clip(p,0.,1.)-x
    b=base-np.clip(p,0.,1.)
    f=b if slot else a
    past=f if past is None else past
    change=peak((f if raw_now is None else raw_now)-past)
    day=smooth(28/255.,64/255.,(x@np.array([.25,.50,.25]))[...,None])
    ridge=mix(1.,1.-.65*smooth(.05,.18,peak(m-x)),day)
    high=lambda a,b:.625*b-.075*a-np.clip(.625*(b-a),-1.5/255.,1.5/255.)
    floor=high(a,b)*mix(.5,1.,day)
    w=(1.-day)*smooth(3.25/255.,9./255.,np.ptp(x,axis=-1,keepdims=True))
    dc=.20*a+grey(.125*a+.25*b)
    bb=a*(1.+a/np.maximum(x,6./255.))
    aa=b*(1.-a/np.maximum(x+a,3./255.))
    u,v=(aa,aa*(1.+aa/np.maximum(x,6./255.))) if slot else (a,bb)
    target=(u-a)+(v-b)+.5*high(u,v)
    conf=smooth(.25/255.,1.5/255.,abs(b-bb))*(1.-day)*(1.-age)*smooth(.5/255.,2./255.,change)
    if slot:
        moving=0.
        if mv is not None:
            valid=np.isfinite(peak(mv))&(np.abs(mv)<=2*np.array([x.shape[1],x.shape[0]])).all(-1,keepdims=True)
            moving=smooth(.05,.5,np.where(valid,peak(mv),0.))
        conf*=mix(smooth(2.5/255.,4./255.,peak(b-bb)),1.,moving)
    light=np.clip(.55*f,-14./255.,14./255.)+.30*f+9.5*(1.-smooth(30./255.,60./255.,grey(x)))*np.clip(f,-18/255.,18/255.)**2
    reach=np.minimum(14/255.,np.minimum(base,1.-base))
    def output(d,gain=ridge):
        v=gain*mix(d,light,gap)
        room=np.maximum(0.,np.where(v>0.,1.-base,base)-.60/255.)
        return base+np.sign(v)*np.minimum(np.minimum(room,reach),abs(v))
    def level(h):
        bound=np.minimum(1.,(1.5/255.)/np.maximum(peak(h),1.e-7))
        return mix(mix(floor,dc+bound*h,w),target,conf)
    def predict(v):
        # Coefficient on the common (mean) part is independent of colour.
        z,t,s,r,j,k=v
        return z*x+s*a+j*b+grey((t-z)*x+(r-s)*a+(k-j)*b)
    ua,ux=n-a,m-x
    U=.35*ua-grey(.125*ua)
    V=.15*chrom(ux)
    full=level(.35*ua+.15*ux-grey(.125*ua+.15*ux))
    zero=level(np.zeros_like(a))
    direct=level(predict(C[:,0]))
    rep=level(predict(C[:,1]))
    h=chrom(a+b+rep)
    out=dict(glide=output(full),onlya=output(level(U)),onlyx=output(level(V)),neither=output(zero),
             direct=output(direct),replica=output(rep),softcap=output(rep-(1.-day)*.45*smooth(3/255.,10/255.,peak(h))*h),
             flatcap=output(zero-(1.-day)*.25*chrom(a+b+zero)))
    out.update({name:output(level(predict(v["rounded"]))) for name,v in J.items()})
    eq=level((-2.*a+b-grey(a))/64.)
    h=chrom(a+b+eq)
    def fade(s):return output(eq-(1.-day)*s*h)
    out.update(equal=output(eq),bound=fade(np.minimum(.32,(.90/255.)/np.maximum(1.e-7,peak(h)))),
               disagree=fade(.42*smooth(.8/255.,4./255.,peak(chrom(b-a)))),
               reserve=fade(.32*(1.-smooth(8/255.,25/255.,np.ptp(x,axis=-1,keepdims=True)))))
    dy=abs((m-x)@L)[...,None]
    if second is None:
        assert np.array_equal(m,x),'Need four per-neighbour distances'
        second=np.zeros_like(dy)
    yedge=mix(1.,1.-.65*smooth(.05,.18,dy),day)
    twotap=mix(1.,1.-.65*smooth(.05,.18,second),day)
    spread=np.ptp(x,axis=-1,keepdims=True)
    def reduce_colour(s,lo,hi):
        return eq-(1.-day)*s*(1.-smooth(lo/255.,hi/255.,spread))*h
    prism=reduce_colour(.36,10.,20.)
    out.update(lightequal=output(eq,yedge),lightreserve=output(reduce_colour(.32,8.,25.),yedge),
               prism=output(prism,yedge),shield=output(prism,twotap))
    return out
def batch(t):
    x,p,q,_,slot,other,past,trust,age,mv=t
    def shape(v):return v[...,None] if np.ndim(v)==np.ndim(x)-1 else v
    n=around(other if slot else p-x)
    return pic(x,p,q,n,around(x),slot,np.clip(shape(age),0.,1.),1.-np.clip(shape(trust),0.,1.),past,mv=mv,second=support(x))
