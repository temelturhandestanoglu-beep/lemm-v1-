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
def pic(x,p,q,n,m,slot=0,age=0.,gap=0.,past=None,diagnose=False,raw_now=None,mv=None):
    """CPU approximation at 3.00. Shared cache and renderer boundaries are tested by Vulkan."""
    base=np.clip(q,0.,1.)
    a=np.clip(p,0.,1.)-x
    b=base-np.clip(p,0.,1.)
    f=b if slot else a
    past=f if past is None else past
    now=f if raw_now is None else raw_now
    day=smooth(28/255.,64/255.,(x@np.array([.25,.5,.25]))[...,None])
    ridge=mix(1.,1.-.65*smooth(.05,.18,peak(m-x)),day)
    high=.625*b-.075*a-np.clip(.625*(b-a),-1.5/255.,1.5/255.)
    floor=high*mix(.5,1.,day)
    na,mx=n-a,m-x
    e=peak(mx);err=peak(na)
    w=(1.-day)*smooth(3.25/255.,9./255.,np.ptp(x,axis=-1,keepdims=True))
    dc=.20*a+grey(.125*a+.25*b)
    def detail(u,v):
        h=.35*u+.15*v-grey(.125*u+.15*v)
        h*=np.minimum(1.,(1.5/255.)/np.maximum(1.e-7,peak(h)))
        return mix(floor,dc+h,w)
    limited=detail(na,mx)
    bb=a*(1.+a/np.maximum(x,6./255.))
    aa=b*(1.-a/np.maximum(x+a,3./255.))
    u,h=(aa,aa*(1.+aa/np.maximum(x,6./255.))) if slot else (a,bb)
    target=(u-a)+(h-b)+.5*(.625*h-.075*u-np.clip(.625*(h-u),-1.5/255.,1.5/255.))
    change=peak(now-past)
    E=peak(b-bb)
    unguarded=smooth(.25/255.,1.5/255.,abs(b-bb))*(1.-day)*(1.-age)
    conf=unguarded*smooth(.5/255.,2./255.,change)
    light=np.clip(.55*f,-14./255.,14./255.)+.30*f+9.5*(1.-smooth(30./255.,60./255.,grey(x)))*np.clip(f,-18/255.,18/255.)**2
    reach=np.minimum(base,1.-base)
    def delta(z,t=1.,test=False):
        d=mix(z,target,unguarded if test else conf*t)
        return ridge*mix(d,light,gap)
    def width(v):return np.maximum(0.,np.where(v>0.,1.-base,base)-.60/255.)
    def finish(z,t=1.,test=False):
        v=delta(z,t,test)
        return base+np.sign(v)*np.minimum(np.minimum(width(v),14/255.),np.minimum(reach,abs(v)))
    v=delta(limited)
    room=width(v)
    factor=np.minimum(1.,np.min(np.minimum(room+.75/255.,14./255.)/np.maximum(1.e-7,abs(v)),axis=-1,keepdims=True))
    channel=base+np.sign(v)*np.minimum(np.minimum(room,14/255.),abs(v))
    shoulder=base+np.clip(channel-base,-reach,reach)
    out=dict(guarded=base+np.sign(v)*np.minimum(room,factor*abs(v)),channel=channel,
        aligned=base+np.clip(channel-base,np.minimum(base-x,0.),np.maximum(base-x,0.)),shoulder=shoulder)
    stable=(1.-smooth(3/255.,13/255.,e))*(1.-smooth(1/255.,6/255.,err))
    out.update(nodetail=finish(mix(floor,dc,w)),editonly=finish(detail(na,0.)),
               inputonly=finish(detail(0.,mx)),support=finish(detail(na*stable,mx*stable)))
    win=smooth(.75/255.,3./255.,E)
    out['bothwin']=finish(limited,win)
    if slot:
        wide=smooth(2.5/255.,4./255.,E)
        moving=0.
        if mv is not None:
            speed=peak(mv)
            valid=np.isfinite(speed)&(np.abs(mv)<=2*np.array([x.shape[1],x.shape[0]])).all(-1,keepdims=True)
            moving=smooth(.05,.5,np.where(valid,speed,0.))
        glide=mix(wide,1.,moving)
        medium=mix(smooth(1.5/255.,3./255.,E),1.,moving)
        out.update(bonly=out['bothwin'],bstrong=finish(limited,smooth(1.5/255.,3.5/255.,E)),
                   bscale=finish(limited,smooth(.08*change,.35*change+.05/255.,E)),
                   bwide=finish(limited,wide),glide=finish(limited,glide))
    else:
        glide=medium=1.
        out.update({k:shoulder for k in ('bonly','bstrong','bscale','bwide','glide')})
    def tuned(lo,hi,up,extra=1.,start=0.):
        keep=1.-smooth(lo/255.,hi/255.,e)
        return detail(na*(smooth(start/255.,up/255.,e)*keep*extra),mx*keep)
    band=tuned(5.,12.,3.,start=.5)
    out.update(bandpass=finish(band),linked=finish(band,glide),broad=finish(tuned(20.,45.,.25),glide),
               taper=finish(tuned(8.,32.,.25),glide),
               woven=finish(tuned(8.,32.,.25,1.-smooth(4./255.,20./255.,err)),glide),
               slope=finish(tuned(8.,32.,.25,np.minimum(1.,.60*e/np.maximum(err,1.e-7))),glide))
    fit=1.-smooth(2/255.,8/255.,err-e)
    far=tuned(20.,45.,.5,fit)
    near=tuned(8.,32.,.5,fit)
    out.update(relative=finish(far,glide),closer=finish(near,glide),gentle=finish(far,medium),gentlenear=finish(near,medium))
    if diagnose:out['unguarded']=finish(limited,test=True)
    return out
def batch(t):
    x,p,q,_,slot,other,past,trust,age,mv=t
    def shape(v):
        return v[...,None] if np.ndim(v)==np.ndim(x)-1 else v
    n=around(other if slot else p-x)
    return pic(x,p,q,n,around(x),slot,np.clip(shape(age),0.,1.),1.-np.clip(shape(trust),0.,1.),past,mv=mv)
