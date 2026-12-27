"""Signed colour increments and residual opposition at reveal. The wall stage is tested in Vulkan."""
import runpy
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
ops=runpy.run_path(str(D/'rgbprojection.py'))
plan=runpy.run_path(str(D/'boughplan.py'))
PLAN,W=plan['PLAN'],plan['W']
PAIRS,SELECT=plan['PAIRS'],plan['SELECT']
old=runpy.run_path(str(D/'supportmodel.py'))
smooth=old['smooth']

def avg(z):
    return ((z[...,0:1]+z[...,1:2])+z[...,2:3])/3.

KEYS=plan['KEYS']

def signed(a,w):
    # Six increments. The value at zero is exactly zero in FP32 and FP64.
    prev=np.zeros_like(a)
    out=np.zeros_like(a)
    for i,t in enumerate((-24.,-6.,0.,6.,24.)):
        u=np.minimum(a,t/255.)-min(0.,t/255.)
        out=out+w[i]*(u-prev)
        prev=u
    return out+w[5]*(a-prev)

def centres(x,p,q):
    a,b,s=p-x,q-p,q-x
    t=b-a
    dx=x-avg(x)
    spread=(dx*dx).sum(-1,keepdims=True)
    chroma=spread/(spread+(18./255.)**2)
    def curve(v,i):return v*abs(v)/((.03125+x[...,i:i+1])+abs(v))
    def root(z):
        u=4.*z
        return z/np.sqrt(1.+u*u)
    r,g,h=b[...,0:1],b[...,1:2],b[...,2:3]
    red,green,blue=x[...,0:1],x[...,1:2],x[...,2:3]
    br=red-.3
    small=(s[...,1:2],curve(t[...,1:2],1),g*chroma,np.clip(a[...,1:2],-4./255.,4./255.),
           t[...,2:3]/(1.+8.*blue),curve(s[...,1:2],1),abs(a[...,1:2]),np.clip(s[...,2:3],-4./255.,4./255.),
           a[...,0:1]*abs(dx[...,0:1]),s[...,0:1]*red,r*(br*br),curve(a[...,0:1],0))
    tt=(t*t).sum(-1,keepdims=True)
    ss=(s*s).sum(-1,keepdims=True)
    support=ss*(1./(ss+tt+12./255.**2))
    gate=tt/(tt+(30./255.)**2)
    u,v,j=s[...,0:1],s[...,1:2],s[...,2:3]
    mid=np.maximum(np.minimum(u,v),np.minimum(np.maximum(u,v),j))
    ra=a[...,2:3]/(1.+8.*blue)
    tb=curve(t[...,2:3],2)
    rb=root(b)
    z=b-rb
    big=(avg(s),avg(t),g,curve(h,2),avg(chroma*t),avg((s*support)*support),
          r/(1.+16.*abs(r)),g/(1.+8.*green),avg(root(s)),avg(np.clip(64.*s,-1.,1.))/64.,
          np.minimum(abs(r),np.minimum(abs(g),abs(h))),mid,tb,j/(1.+16.*abs(j)),ra,avg(rb),
          gate*z[...,0:1],gate*z[...,1:2],gate*z[...,2:3],gate*ra,gate*tb,gate*(avg(t)*chroma))
    result={}
    for key,features in zip(KEYS,(small,big)):
        w=W[key]
        shift=sum(k*v for k,v in zip(w[:-6],features,strict=True))
        hue=signed(a,w[-6:])
        result[key]=shift+(hue-avg(hue))
    return result

def innovation(f,r,gap,age,slot,valid):
    a,b=old['VAR'][slot]['identity']
    err=(r-(.6*gap)*f)-(1.-gap)*f
    ff=(f*f).sum(-1,keepdims=True)
    rr=(err*err).sum(-1,keepdims=True)
    noise=3.*(a+.25)/255.**2+b*ff
    opposed=np.maximum(0.,-(f*err).sum(-1,keepdims=True))
    delta=opposed/((ff+rr)+noise)
    return np.where(valid,0.,(np.clip(age,0.,1.)*(1.-gap))*delta)

def pic(x,p,q,*,slot=0,past=None,age=0.,gap=0.,raw=None,usable=True,change=-1.,**_):
    age,gap,change=(np.asarray(z,dtype=x.dtype)for z in (age,gap,change))
    p,q=np.clip(p,0.,1.),np.clip(q,0.,1.)
    a,b=p-x,q-p
    f,r=(b,a)if slot else (a,b)
    if raw is None:raw=f
    valid=np.asarray(usable)&(gap<1.)
    u=np.where(valid,raw-(raw if past is None else past),0.)
    curve=np.minimum(a*a/np.maximum(x,6./255.),.5*abs(a))
    v=b-a-curve if slot else a+curve-b
    peak=lambda z:np.max(abs(z),axis=-1,keepdims=True)
    amplitude=smooth(.5/255.,2./255.,peak(u))*smooth(.5/255.,2./255.,peak(v))
    recovery=np.where(np.asarray(usable)&(gap<1.),(1.-np.clip(age,0.,1.))*amplitude,0.)
    local=np.where(change<0.,1.,smooth(.5/255.,3./255.,change))
    gain=(1.0078125 if slot else 1.6328125)*recovery
    delta=(gain*local)*np.clip(v,np.minimum(u,0.),np.maximum(u,0.))
    shift=(1.-gap)*delta.mean(-1,keepdims=True)
    fixed=centres(x,p,q)
    lo,hi=ops['bounds'](q)
    refresh=innovation(f,r,gap,age,slot,valid)
    delta0=old['correction'](f,r,f,gap,old['VAR'][slot]['identity'])
    out={}
    for active in (False,True):
        k=refresh if active else 0.
        amount=gap+k
        use=amount>0.
        if np.any(use):
            step=delta0+k*((f-r)-delta0)
            step=np.clip(step,np.maximum(-p,-q),np.minimum(1.-p,1.-q))if slot else np.clip(step,-q,1.-q)
            h=q+step
            transported=centres(x,p+step if slot else p,h)
        for name,(key,extra) in PLAN.items():
            if extra!=active:continue
            d=fixed[key]
            if np.any(use):
                wanted=np.clip((h-q)+transported[key],lo,hi)
                diff=wanted-d
                mean=avg(diff)
                alt=np.where(amount>=1.,wanted,(d+mean)+amount*(diff-mean))
                d=np.where(use,alt,d)
            out[name]=q+ops['protect'](q,d+shift)
    return {n:out[n]for n in PLAN}

def batch(t):
    x,p,q,_,slot,_,past,trust,age,_=t
    def shape(v):return v[...,None] if np.ndim(v)==x.ndim-1 else v
    trust=shape(trust)
    return pic(x,p,q,slot=slot,past=past,age=shape(age),gap=1.-np.clip(trust,0.,1.),usable=trust>=.999)
