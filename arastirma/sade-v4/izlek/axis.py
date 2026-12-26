"""Independent CPU implementations of the centre-only and spatial variants at 3.00."""
from pathlib import Path
import json,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'omuz'))
from candidates import smooth, peak, grey, around, mix
sys.path.pop(0)
fits=json.loads((D/"evidence/solve.json").read_text())["models"]
def chrom(z):return z-grey(z)
L=np.array([.2126,.7152,.0722])
def support(x):
    l=x@L
    k=[np.abs(np.roll(l,u,j)-l)for j in (0,1) for u in (1,-1)]
    return np.partition(np.stack(k),1,axis=0)[1,...,None]
def pic(x,p,q,n,m,slot=0,age=0.,gap=0.,past=None,diagnose=False,raw_now=None,mv=None,second=None,field=None):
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
    moving=0.
    if mv is not None:
        valid=np.isfinite(peak(mv))&(np.abs(mv)<=2*np.array([x.shape[1],x.shape[0]])).all(-1,keepdims=True)
        moving=smooth(.05,.5,np.where(valid,peak(mv),0.))
    if slot:
        conf*=mix(smooth(2.5/255.,4./255.,peak(b-bb)),1.,moving)
    light=np.clip(.55*f,-14./255.,14./255.)+.30*f+9.5*(1.-smooth(30./255.,60./255.,grey(x)))*np.clip(f,-18/255.,18/255.)**2
    reach=np.minimum(14/255.,np.minimum(base,1.-base))
    def output(d,gain=ridge):
        v=gain*mix(d,light,gap)
        room=np.maximum(0.,np.where(v>0.,1.-base,base)-.60/255.)
        return base+np.sign(v)*np.minimum(np.minimum(room,reach),abs(v))
    h=(-2.*a+b-grey(a))/64.
    h=h*np.minimum(1.,(1.5/255.)/np.maximum(peak(h),1.e-7))
    start=mix(floor,dc+h,w)
    second=support(x) if second is None else second
    gate=mix(1.,1.-.65*smooth(.05,.18,second),day)
    spread=np.ptp(x,axis=-1,keepdims=True)
    factor=.36*(1.-day)*(1.-smooth(10./255.,20./255.,spread))
    def finish(d,g=gate,j=factor):
        return output(d-j*chrom(a+b+d),g)
    delta=(f if raw_now is None else raw_now)-past
    suggestion=target-start
    capped=np.clip(suggestion,np.minimum(delta,0.),np.maximum(delta,0.))
    update=conf*suggestion
    out=dict(shield=finish(mix(start,target,conf)),anchor=finish(start),
             vector=finish(start+conf*capped),common=finish(start+grey(update)))
    miss=a*(1.+.4*a/np.maximum(x,6./255.))-b
    tether=start+(1.-day)*.5*np.clip(miss,-1.5/255.,1.5/255.)
    elastic=start+(1.-day)*.75*miss/(1.+127.5*abs(miss))
    orbit=mix(tether,target,conf*moving)
    out.update(tether=finish(tether,1.),elastic=finish(elastic,1.),
               orbit=finish(orbit,1.),sail=output(orbit,1.))
    def model(key):
        c,h,j,k,f,l,s,t=fits[key]['rounded']
        signal=c*a+j*b+grey((h-c)*a+(k-j)*b)
        step=s*delta+grey((t-s)*delta) if slot else f*delta+grey((l-f)*delta)
        signal+=step*((1.-age)*(1.-smooth(.5/255.,2/255.,change)))
        return mix(mix(signal,floor,day),target,conf)
    tempo=model('joint')
    out.update(photo=output(model('photo'),1.),slopefit=output(model('phase'),1.),
               tempo=output(tempo,1.),weft=finish(tempo,1.))
    # The other four terms in the existing group sum are at (±4,±4).
    if field is None:field=np.zeros_like(delta)
    vv=np.sum(delta*delta,-1,keepdims=True)
    r=np.sum(delta*field,-1,keepdims=True)/np.maximum(vv,(.015625/255.)**2)
    agree=smooth(.125,.75,r)
    linked=np.maximum(agree,moving)
    joint=model_raw(a,b,slot,delta)
    stable,v=joint
    speed=v*((1.-age)*(1.-smooth(.5/255.,2./255.,change)))
    def corrected(base,rate):
        return mix(mix(base+speed*rate,floor,day),target,conf*linked)
    pulse=mix(tether,target,conf*linked)
    ripple=corrected(stable,linked)
    bank=corrected(stable+.5*np.clip(miss,-1.5/255.,1.5/255.),linked)
    wake=corrected(stable,np.maximum(agree,smooth(.015,.1,moving)))
    out.update(pulse=finish(pulse,1.),ripple=output(ripple,1.),bank=output(bank,1.),wake=output(wake,1.))
    return out
def model_raw(a,b,slot,delta):
    c,h,j,k,f,l,s,t=fits['joint']['rounded']
    raw=c*a+j*b+grey((h-c)*a+(k-j)*b)
    v=s*delta+grey((t-s)*delta) if slot else f*delta+grey((l-f)*delta)
    return raw,v
def batch(t):
    x,p,q,_,slot,other,past,trust,age,mv=t
    def shape(v):return v[...,None] if np.ndim(v)==np.ndim(x)-1 else v
    n=around(other if slot else p-x)
    delta=(q-p if slot else p-x)-past
    r=np.pad(delta,((4,4),(4,4),(0,0)),mode='edge')
    field=.25*(r[:-8,:-8]+r[8:,:-8]+r[:-8,8:]+r[8:,8:])
    return pic(x,p,q,n,around(x),slot,np.clip(shape(age),0.,1.),1.-np.clip(shape(trust),0.,1.),past,mv=mv,second=support(x),field=field)
