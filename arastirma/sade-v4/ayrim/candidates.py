"""CPU approximation to the upper-strength shader. Every method receives the same first two stages."""
import numpy as np
def smooth(lo,hi,v):
    k=np.clip((v-lo)/(hi-lo),0.,1.)
    return k*k*(3.-2.*k)
def peak(z):return np.max(abs(z),axis=-1,keepdims=True)
def grey(z):return np.mean(z,axis=-1,keepdims=True)
def around(x):
    return .25*(np.roll(x,1,0)+np.roll(x,-1,0)+np.roll(x,1,1)+np.roll(x,-1,1))
def mix(y,z,w):return y+w*(z-y)
def pic(x,p,q,n,m,slot=0,age=0.,gap=0.,past=None):
    base=np.clip(q,0.,1.)
    a=np.clip(p,0.,1.)-x
    b=base-np.clip(p,0.,1.)
    f=b if slot else a
    past=f if past is None else past
    lum=(x@np.array([.25,.50,.25]))[...,None]
    k=smooth(17./255.,47./255.,lum)
    lift=smooth(10./255.,48./255.,lum)
    daylight=smooth(28./255.,64./255.,lum)
    ridge=lambda col:1.-.65*smooth(.05,.18,peak(col-x))
    r=ridge(m)
    high=.625*b-.075*a-np.clip(.625*(b-a),-1.5/255.,1.5/255.)
    sh=1.-smooth(30./255.,60./255.,grey(x))
    short=np.clip(f,-18/255.,18/255.)
    light=np.clip(.55*f,-14./255.,14./255.)+.30*f+9.5*sh*short*short
    tint=base-base[...,1:2]
    tint-=grey(tint)
    cap=np.minimum(.5*peak(tint),2./255.)
    def shade(n1,m1):
        low=.25*a+grey(.375*b-.0625*a+.125*(n1-a))
        pig=.025*a-.03125*b+.40*(n1-a)-.15*(x-m1)
        pig-=grey(pig)
        pig*=np.minimum(1.,cap/np.maximum(peak(pig),1.e-7))
        return mix(low,high,k)+(1.-k)*pig
    dc=shade(n,m)
    h=smooth(.75/255.,6./255.,peak(f-past))
    ab=peak(a-b)
    deny=smooth(1.75/255.,5./255.,ab) if slot else smooth(.4/255.,2.5/255.,ab)
    risk=h*deny*(1.-age)
    old=1.75*b-a if slot else 1.25*a-b
    temp=soft=old
    if slot:
        e=past-b
        y=grey(e)
        z=e-y
        def adj(u,v):return (u*np.minimum(y,0.)+v*z)*(1.-smooth(0.,6./255.,y))-.125*np.maximum(y,0.)
        temp=old+adj(.5,.75)
        soft=1.55*b-a+adj(.75,.5)
    def goal(d,v=temp,t=risk):return mix(d,v,t)
    def put(d,gain=r):
        v=gain*mix(d,light,gap)
        room=np.maximum(0.,np.where(v>0.,1.-base,base)-.51/255.)
        bound=np.minimum(room,14./255.)/np.maximum(abs(v),1.e-7)
        return np.clip(base+v*np.minimum(1.,bound.min(axis=-1,keepdims=True)),0.,1.)
    out=dict(pulse4=put(high),dim=put(high*lift),chroma=put(dc),muted=put(dc*lift),
        timing=put(goal(dc,old)),split=put(goal(dc)),gentle=put(goal(dc,soft)),direct=put(goal(high)))
    if np.max(age)==0.:
        out.update(aclean=out['split'],xclean=out['split'],bothclean=out['split'])
    else:
        omit=age*(1.-gap)
        na,ma=mix(n,a,omit),mix(m,x,omit)
        out.update(aclean=put(goal(shade(na,m))),xclean=put(goal(shade(n,ma)),ridge(ma)),
                   bothclean=put(goal(shade(na,ma)),ridge(ma)))
    px,pn=peak(m-x),peak(n-a)
    def clean(u,v,l,h):
        omit=1.-(1.-smooth(u/255.,v/255.,px))*(1.-smooth(l/255.,h/255.,pn))
        na,ma=mix(n,a,omit),mix(m,x,omit)
        return shade(na,ma),ridge(ma)
    sim,rs=clean(4.,18.,1.5,7.)
    near,rl=clean(3.,13.,1.,6.)
    day=mix(1.,r,daylight)
    out.update(similar=put(goal(sim),rs),even=put(high,day),local=put(near,rl),
        round=put(high*mix(.5,1.,daylight),day),
        calm9=put(goal(near,temp,risk*smooth(1.5/255.,6./255.,ab)),rl))
    return out
def batch(t):
    x,p,q,_,slot,other,past,trust,age,_=t
    n=around(other if slot else p-x)
    def shape(v):
        if np.ndim(v)==np.ndim(x)-1:return v[...,None]
        return v
    # Proxy surfaces with no projected support use trust as a surrogate for the absent neighbourhood.
    return pic(x,p,q,n,around(x),slot,np.clip(shape(age),0.,1.),1.-np.clip(shape(trust),0.,1.),past)
