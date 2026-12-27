"""Fit a common neutral displacement to one or both observed pass errors."""
from pathlib import Path
from types import FunctionType
import sys
import numpy as np
import keel38 as k
from keel38 import D, NETS, h, replace, sha, t
from rudder34 import GATE,WALL

NAMES=('plum','sill','lintel','jamb')
ROUTE='if (pc.strength_delta > 0.0) { o = v4_picture(b.rgb,first,o); }'
Q="""precise vec3 e39=clamp(g_both,0.,1.)-clamp(o,0.,1.);
                    precise float b39=(e39.r+e39.g)+e39.b;"""
P="""
                    precise vec3 p39=clamp(g_first,0.,1.)-clamp(first,0.,1.);
                    precise float a39=2.*((p39.r+p39.g)+p39.b);"""
SOLVE={'sill':'b39','lintel':'(a39+4.*b39)/5.',
       'jamb':'max(0.,min(a39,b39))+min(0.,max(a39,b39))'}
GUARD="""if (pc.strength_delta > 0.0) {
                precise vec3 lit39=v4_picture(b.rgb,first,o);
                if(measured34){
                    @FIT@
                    precise float q39=roundEven((@LAW@)*85.);
                    precise vec3 old39=lit39*255.;
                    precise float shift39=clamp(q39,ceil(-min(old39.r,min(old39.g,old39.b))),
                                                     floor(255.-max(old39.r,max(old39.g,old39.b))));
                    if(shift39!=0.){
                        precise vec3 next39=lit39+vec3(shift39/255.);
                        precise vec3 reserve39=max(old39,next39*255.)*(1./1024.)+vec3(1./32768.);
                        if(all(greaterThan(abs(fract(old39)-.5),reserve39)))lit39=next39;
                    }
                }
                o=lit39;
            }"""

def target(name,p,q):
    a=2.*p.mean(axis=-1)
    b=q.mean(axis=-1)
    if name=='sill':return b
    if name=='lintel':return (a+4.*b)/5.
    if name=='jamb':return np.maximum(0,np.minimum(a,b))+np.minimum(0,np.maximum(a,b))
    raise ValueError(name)

def move(rgb,q):
    old=rgb*np.float32(255)
    shift=np.clip(np.rint(q),np.ceil(-old.min(-1)),np.floor(255-old.max(-1))).astype('f')
    next_rgb=rgb+(shift/np.float32(255))[...,None]
    reserve=np.maximum(old,next_rgb*np.float32(255))/np.float32(1024)+np.float32(1/32768)
    good=(np.abs((old-np.floor(old))-.5)>reserve).all(-1)&(shift!=0)
    return np.where(good[...,None],next_rgb,rgb),np.where(good,shift,0)

def change(src,name):
    if name not in SOLVE:raise ValueError(name)
    code=GUARD.replace('@FIT@',Q+('' if name=='sill' else P)).replace('@LAW@',SOLVE[name])
    return replace(replace(src,WALL,GATE+WALL),ROUTE,code)

def laws(src):
    root=k.laws(src)['keel38']
    return dict(plum=src,**{n:change(root,n)for n in NAMES[1:]})

def sources():
    return {**k.sources(),**{f:sha(D/f) for f in ('sill39.py','SILL39-PLAN.md','test_sill39.py',
               'evidence/neutral39.json','evidence/ballast37brake.json','evidence/keel38stats.json')}}

harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=h.p.h.r.c.r.l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if len(sys.argv)!=3 or not __debug__:raise SystemExit('archived Orchard directory and fresh run path')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
