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
def pic(x,p,q,n,m,slot=0,age=0.,gap=0.,past=None,diagnose=False,raw_now=None):
    base=np.clip(q,0.,1.)
    a=np.clip(p,0.,1.)-x
    b=base-np.clip(p,0.,1.)
    f=b if slot else a
    past=f if past is None else past
    lum=(x@np.array([.25,.50,.25]))[...,None]
    daylight=smooth(28./255.,64./255.,lum)
    ridge=lambda col:1.-.65*smooth(.05,.18,peak(col-x))
    r=ridge(m)
    high=.625*b-.075*a-np.clip(.625*(b-a),-1.5/255.,1.5/255.)
    sh=1.-smooth(30./255.,60./255.,grey(x))
    short=np.clip(f,-18/255.,18/255.)
    light=np.clip(.55*f,-14./255.,14./255.)+.30*f+9.5*sh*short*short
    day=mix(1.,r,daylight)
    def put(d,lit=light):
        v=day*mix(d,lit,gap)
        room=np.maximum(0.,np.where(v>0.,1.-base,base)-.51/255.)
        bound=np.minimum(room,14./255.)/np.maximum(abs(v),1.e-7)
        return np.clip(base+v*np.minimum(1.,bound.min(axis=-1,keepdims=True)),0.,1.)
    rnd=high*mix(.5,1.,daylight)
    out=dict(round=put(rnd),low25=put(high*mix(.25,1.,daylight)),
             low37=put(high*mix(.375,1.,daylight)),low62=put(high*mix(.625,1.,daylight)))
    spread=np.ptp(x,axis=-1,keepdims=True)
    w=(1.-daylight)*smooth(3.25/255.,9./255.,spread)
    na,mx=n-a,m-x
    dc0=.20*a+grey(.125*a+.25*b)
    detail=.35*na+.15*mx-grey(.125*na+.15*mx)
    cap=1.-smooth(4./255.,20./255.,peak(mx))
    out.update(spread=put(mix(rnd,dc0+detail,w)),
        fade=put(mix(rnd,dc0+detail,(1.-daylight)*smooth(1.5/255.,12./255.,spread))),
        bound=put(mix(rnd,dc0+cap*detail,w)))
    detail*=np.minimum(1.,(1.5/255.)/np.maximum(1.e-7,peak(detail)))
    limited=mix(rnd,dc0+detail,w)
    bb=a*(1.+a/np.maximum(x,6./255.))
    aa=b*(1.-a/np.maximum(x+a,3./255.))
    u,v=(aa,aa*(1.+aa/np.maximum(x,6./255.))) if slot else (a,bb)
    target=(u-a)+(v-b)+.5*(.625*v-.075*u-np.clip(.625*(v-u),-1.5/255.,1.5/255.))
    sig=smooth(.5/255.,2./255.,peak(f-past))*(1.-daylight)*(1.-age)
    conf=smooth(.25/255.,1.5/255.,abs(b-bb))
    track=conf*sig
    layer=mix(limited,target,track)
    out.update(limited=put(limited),ratio=put(mix(rnd,target,smooth(1.5/255.,3./255.,abs(b-bb))*sig)),
               tracking=put(mix(rnd,target,track)),layer=put(layer))
    lit=light+(1.-daylight)*(mix(.275*f,.20*f+.375*grey(f),w)-.55*f)
    nearby=mix(rnd,dc0+detail*((1.-smooth(5/255.,25/255.,peak(mx)))*(1.-age)),w)
    out.update(comp=put(limited,lit),bridge=put(layer,lit),nearby=put(nearby,lit),
        window=put(mix(nearby,target,track*smooth(.75/255.,3./255.,peak(b-bb))),lit))
    # Follow-up shader reads two raw increments. Only the dedicated probe supplies
    # raw_now; the standard proxy approximates it by the current displayed edit.
    def corrected(delta,illum):
        v=day*mix(delta,illum,gap)
        room=np.maximum(0.,np.where(v>0.,1.-base,base)-.60/255.)
        bounds=np.minimum(room+.75/255.,14./255.)/np.maximum(abs(v),1.e-7)
        scale=np.minimum(1.,bounds.min(axis=-1,keepdims=True))
        return base+np.sign(v)*np.minimum(abs(v)*scale,room)
    if raw_now is None:
        joint=layer
    else:
        mask=smooth(.5/255.,2./255.,peak(raw_now-past))*(1.-daylight)*(1.-age)
        joint=mix(limited,target,conf*mask)
    term=9.5*sh*short*short
    signed_light=lit-term+term/(1.+19.*np.maximum(-short,0.))
    out.update(guarded=corrected(joint,light),signedfix=corrected(joint,signed_light))
    if diagnose:out['unguarded']=put(mix(rnd,target,conf*(1.-daylight)*(1.-age)))
    return out
def batch(t):
    x,p,q,_,slot,other,past,trust,age,_=t
    n=around(other if slot else p-x)
    def shape(v):
        if np.ndim(v)==np.ndim(x)-1:return v[...,None]
        return v
    # Proxy surfaces with no projected support use trust as a surrogate for the absent neighbourhood.
    return pic(x,p,q,n,around(x),slot,np.clip(shape(age),0.,1.),1.-np.clip(shape(trust),0.,1.),past)
