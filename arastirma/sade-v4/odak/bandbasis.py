"""Coherent, chromatic and residual components of two RGB displacements."""
import numpy as np

def dot(a,b):
    return (a*b).sum(-1,keepdims=True)

def coords(x,s,t):
    # A bounded expansion in the angular relationship of the two edits.
    # Denominator includes a two-code error in each of the three channels.
    d=12./255.**2
    ss,tt=dot(s,s),dot(t,t)
    inv=1./(ss+tt+d)
    bend=dot(s,t)*inv
    noise=tt*inv
    shear=t-s*(dot(s,t)/(ss+d))
    grey=s.mean(-1,keepdims=True)
    hue=s-grey
    fraction=dot(hue,hue)/(ss+d)
    offset=x-x.mean(-1,keepdims=True)
    spread=dot(offset,offset)
    chroma=spread/(spread+(18./255.)**2)
    # Luminance and RGB may have different uncertainty.
    same=dot(hue,offset)/(ss+spread+d)
    gain=ss/(ss+(12./255.)**2)
    day=(x[...,0:1]+2.*x[...,1:2]+x[...,2:3])*.25
    density=day/(day+32./255.)
    support=ss*inv
    return bend,noise,shear,fraction,chroma,same,gain,density,support

def signals(x,s,t):
    bend,noise,shear,fraction,chroma,same,gain,density,support=coords(x,s,t)
    return [s,t,bend*s,shear,noise*s,noise*t,gain*s,gain*t,
            density*s,density*t,fraction*s,fraction*t,chroma*s,chroma*t,
            same*s,same*t,abs(s),abs(t),density*abs(s),gain*abs(s),
            s*np.clip(4.*(x-x.mean(-1,keepdims=True)),-1.,1.),s*support*support]

def features(x,s,t):
    for v in signals(x,s,t):
        yield v
        yield np.broadcast_to(v.mean(-1,keepdims=True),v.shape)

def anchors(x,s,t):
    bend,noise,shear,fraction,chroma,same,gain,density,support=coords(x,s,t)
    # Statistical uncertainty of an RGB direction differs from that of its mean.
    w=(1.-gain)*support
    avg=.5*s
    forward=(s+t)*(.5+bend)
    return {'free':(0.*s,0.*s),'ray':(w,forward),'common':(w,avg),
            'hue':(w*(1.-fraction),forward),'neutral':(w*(1.-chroma),avg)}
