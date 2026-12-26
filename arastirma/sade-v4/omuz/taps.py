"""Independent CPU follow-up. Control each neighbour before averaging, and test a luma-only variant."""
import numpy as np
from candidates import smooth,peak,grey,around,mix
def assess(x,p,q,neighbours,slot=0,past=None,age=0.,gap=0.,mv=None):
    base=np.clip(q,0.,1.)
    a=np.clip(p,0.,1.)-x
    b=base-np.clip(p,0.,1.)
    f=b if slot else a
    day=smooth(28/255.,64/255.,(x@np.array([.25,.5,.25]))[...,None])
    high=.625*b-.075*a-np.clip(.625*(b-a),-1.5/255.,1.5/255.)
    floor=high*mix(.5,1.,day)
    dc=.20*a+grey(.125*a+.25*b)
    w=(1.-day)*smooth(3.25/255.,9./255.,np.ptp(x,axis=-1,keepdims=True))
    light=np.clip(.55*f,-14./255.,14./255.)+.30*f+9.5*(1.-smooth(30./255.,60./255.,grey(x)))*np.clip(f,-18/255.,18/255.)**2
    target=conf=0.
    if past is not None:
        bb=a*(1.+a/np.maximum(x,6./255.))
        aa=b*(1.-a/np.maximum(x+a,3./255.))
        u,h=(aa,aa*(1.+aa/np.maximum(x,6./255.))) if slot else (a,bb)
        target=(u-a)+(h-b)+.5*(.625*h-.075*u-np.clip(.625*(h-u),-1.5/255.,1.5/255.))
        conf=smooth(.25/255.,1.5/255.,abs(b-bb))*(1.-day)*(1.-age)*smooth(.5/255.,2./255.,peak(f-past))
        if slot:
            moving=smooth(.05,.5,peak(mv)) if mv is not None else 0.
            conf*=mix(smooth(2.5/255.,4./255.,peak(b-bb)),1.,moving)
    reach=np.minimum(14/255.,np.minimum(base,1.-base))
    sx=sum(ng[0] for ng in neighbours)*.25-x
    sa=sum(ng[1] for ng in neighbours)*.25-a
    ridge=mix(1.,1.-.65*smooth(.05,.18,peak(sx)),day)
    def output(h,gain=ridge):
        h=h*np.minimum(1.,(1.5/255.)/np.maximum(1.e-7,peak(h)))
        d=mix(mix(floor,dc+h,w),target,conf)
        v=gain*mix(d,light,gap)
        room=np.maximum(0.,np.where(v>0.,1.-base,base)-.60/255.)
        return base+np.sign(v)*np.minimum(np.minimum(room,reach),abs(v))
    def detail(na,mx):return .35*na+.15*mx-grey(.125*na+.15*mx)
    def lum(z):return (z@np.array([.2126,.7152,.0722]))[...,None]
    def trimmed(seq):
        lo=np.minimum(np.minimum(seq[0],seq[1]),np.minimum(seq[2],seq[3]))
        hi=np.maximum(np.maximum(seq[0],seq[1]),np.maximum(seq[2],seq[3]))
        return .5*(sum(seq)-lo-hi)
    keepx=keepa=both=0.
    all_d=[]
    for xx,aa in neighbours:
        dx=xx-x
        da=aa-a
        weight=.25*(1.-smooth(12/255.,40/255.,peak(dx)))
        keepx+=weight*dx
        keepa+=weight*da
        both+=weight*(1.-smooth(3/255.,12/255.,peak(da)-peak(dx)))*da
        all_d.append(detail(da,dx))
    mid=trimmed(all_d)
    # Local colour residuals are zero-mean. The scalar branch cannot read hue from neighbouring inputs.
    scalar=lum(sx)
    neutral_gain=mix(1.,1.-.65*smooth(.05,.18,abs(scalar)),day)
    level=.15*scalar
    return dict(glide=output(detail(sa,sx)),before=output(detail(keepa,keepx)),
                matched=output(detail(both,keepx)),trimmed=output(mid),
                luma=output(level,neutral_gain),opponent=output(.15*(keepx-grey(keepx))),
                luminance=output(.225*grey(both)),split=output(.225*grey(both)+.15*(keepx-grey(keepx))))
def batch(t):
    x,p,q,_,slot,other,past,trust,age,mv=t
    def shape(v):return v[...,None] if np.ndim(v)==np.ndim(x)-1 else v
    z=other if slot else p-x
    ng=[(np.roll(x,i,j),np.roll(z,i,j))for j in (0,1) for i in (1,-1)]
    return assess(x,p,q,ng,slot,past,np.clip(shape(age),0.,1.),1.-np.clip(shape(trust),0.,1.),mv)
