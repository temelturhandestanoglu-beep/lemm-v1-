"""Upper-strength display from the two shared Mochi RGB stages. No older display input."""
import numpy as np
def smooth(lo,hi,v):
    k=np.clip((v-lo)/(hi-lo),0.,1.)
    return k*k*(3.-2.*k)
def peak(z):return np.max(abs(z),axis=-1,keepdims=True)
def grey(z):return np.mean(z,axis=-1,keepdims=True)
def around(x):
    return .25*(np.roll(x,1,0)+np.roll(x,-1,0)+np.roll(x,1,1)+np.roll(x,-1,1))
def pic(x,p,q,n,m,slot=0,age=0.,gap=0.,past=None):
    base=np.clip(q,0.,1.)
    a=np.clip(p,0.,1.)-x
    b=base-np.clip(p,0.,1.)
    f=b if slot else a
    k=smooth(17./255.,47./255.,(x@np.array([.25,.50,.25]))[...,None])
    ridge=1.-.65*smooth(.05,.18,peak(m-x))
    def mix(y,z,w):return y+w*(z-y)
    def bounded(v,lim,protect=False):
        d=ridge*v
        room=np.where(d>0.,1.-base,base)
        if protect:room=np.maximum(0.,room-.51/255.)
        bound=np.minimum(room,lim/255.)/np.maximum(abs(d),1.e-7)
        return np.clip(base+d*np.minimum(1.,bound.min(axis=-1,keepdims=True)),0.,1.)
    luma=mix(.3125*b-.0625*a+.125*(n-a),.25*b-.0625*a+.125*(a-n),k)
    axis=mix(.25*a+.0625*b,.0625*a+.5*b,k)+grey(luma)
    bad=smooth(.013,.073,peak(a-b))
    trim=mix(mix(axis,.5*a,.625*bad),.98*f,gap)*(1.-.65*age)
    clear=mix(.125*a+.5625*b,.93*f,gap)*(1.-.86*age)
    out=dict(linear=bounded(.1875*a+.4375*b,7),axis=bounded(axis,9),
             trim=bounded(trim,7),clear=bounded(clear,7))
    center=mix(.25*a+.0625*b,.0625*a+.5*b,k)+grey(mix(.3125*b,.25*b,k)-.0625*a)
    high=.625*b-.075*a-np.clip(.625*(b-a),-1.5/255.,1.5/255.)
    low=.25*a+grey(.375*b-.0625*a+.125*(n-a))
    short=np.clip(f,-18/255.,18/255.)
    wanted=mix(.55*f+.25*grey(f)+12.*short*short,.85*f,k)
    raw=mix(low,high,k)
    past=f if past is None else past
    risk=smooth(.75/255.,6./255.,peak(f-past))*smooth(.75/255.,4./255.,peak(a-b))*(1.-age)
    jump=mix(raw,1.48*f-(a if slot else b),risk)
    sh=1.-smooth(30./255.,60./255.,grey(x))
    want2=np.clip(.55*f,-14./255.,14./255.)+.30*f+9.5*sh*short*short
    out.update(neutral=bounded(center,14,True),luma=bounded(mix(raw,wanted,gap),14,True),
               pulse4=bounded(mix(high,want2,gap),14,True),react=bounded(mix(jump,wanted,gap),14,True))
    wanted3=mix(.6*f+.3*grey(f),.85*f,k)+9.*sh*short*short
    stale=(1.875 if slot else 1.125)*f-(a if slot else b)
    def response(z):
        neutral=raw+(1.-k)*(z-grey(z))
        return bounded(mix(mix(neutral,stale,risk),wanted3,gap),14,True)
    out.update(phase=response(0.*a),relay=response(.3*(n-a)),
        prism=response(.025*a-.03125*b+.40*(n-a)-.15*(x-m)),
        grain8=response(.1125*a-.05*b+.50*(n-a)-.1875*(x-m)+.04*x))
    pigment=.025*a-.03125*b+.40*(n-a)-.15*(x-m)
    pigment-=grey(pigment)
    tint=base-grey(base)
    def limited(g,c,signal=risk):
        strength=np.minimum(1.,np.minimum(g*peak(tint),c/255.)/np.maximum(peak(pigment),1.e-7))
        dc=raw+(1.-k)*pigment*strength
        return bounded(mix(mix(dc,stale,signal),wanted3,gap),14,True)
    delta=raw-grey(raw)
    dot=lambda a,b:np.sum(a*b,-1,keepdims=True)
    scale=np.clip(dot(delta+(1.-k)*pigment,tint)/np.maximum(dot(tint,tint),1.e-7),-.3,.3)
    ray=raw-delta+scale*tint
    steady=smooth(1.5/255.,8./255.,peak(f-past))*smooth(1.5/255.,5./255.,peak(a-b))*(1.-age)
    out.update(veil=limited(.35,1.5),ray=bounded(mix(mix(ray,stale,risk),wanted3,gap),14,True),
        shield=limited(.5,2.),quiet4=limited(.5,2.,steady))
    return out
def batch(t):
    x,p,q,_,slot,other,past,trust,age,_=t
    n=around(other if slot else p-x)
    def shape(v):
        if np.ndim(v)==np.ndim(x)-1:return v[...,None]
        return v
    # Proxy surfaces with no projected support use trust as a surrogate for the absent neighbourhood.
    return pic(x,p,q,n,around(x),slot,np.clip(shape(age),0.,1.),1.-np.clip(shape(trust),0.,1.),past)
