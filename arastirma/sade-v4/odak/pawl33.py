"""Detect a contradictory boundary crossing before extrapolating a network response."""
import sys
from pathlib import Path
from types import FunctionType
import numpy as np
import pinion31 as p
from pinion31 import scale,D,sha,t,replace,NETS

NAMES=('plum','pawl','ratchet','axle')

def solve(k,x,i,f):
    """Only an unpaired, untrusted second pass on a flat centre, with no matching observation."""
    if k not in NAMES[1:]:raise ValueError(k)
    b=scale(i)
    a=p.project('pinion',i,x,f)
    e=i-x
    bad=(np.minimum(i,1.-i)>0)&(np.minimum(2*i-x,1.-2*i+x)<0)&(f*e<0)
    if np.any(np.abs(f)>b):bad[:]=False
    if k!='pawl':
        width=p.H*(np.abs(1.-2.*i)+p.H)
        bad &= np.abs(a)*width>p.H*(b-width)
    u=(f+e)*.5 if k=='axle' else f
    a=np.where(bad,u,a)
    z=np.clip(x+a,0.,1.)
    return a,np.where(bad,u,p.project('pinion',i,z,f)),bad

GATE='if(!trustT && flatR26){'
ACCEPT='if(v4_abs(predicted26-obsT)<=.5/255.){'
FIRST='shown[0]=(paired28 && pc.slot==1u)?pairA28:dT;'
SECOND='if(paired28)nextT=pairB28;'

def change(src,k):
    if k not in NAMES[1:]:raise ValueError(k)
    src=replace(src,'bool trustT=false;','bool trustT=false; bvec3 flag33=bvec3(false); vec3 share33=vec3(0.);')
    src=replace(src,GATE,'bool has33=false;\n                    '+GATE)
    src=replace(src,ACCEPT,ACCEPT+'has33=true;')
    eq='' if k=='pawl' else '''
                        const float half33=.5/255.;
                        precise vec3 w33=half33*(abs(1.-2.*inputT)+half33);
                        flag33=mix(bvec3(false),flag33,greaterThan(abs(dT)*w33,half33*(normT-w33)));'''
    share='(.5*(obsT+e33))' if k=='axle' else 'obsT'
    src=replace(src,FIRST,'''if(flatR26 && !trustT && !has33 && pc.slot==1u && all(lessThanEqual(abs(obsT),normT))){
                        precise vec3 e33=inputT-xT;
                        precise vec3 edge33=inputT+e33;
                        flag33=lessThan(min(edge33,1.-edge33),vec3(0.));
                        flag33=mix(bvec3(false),flag33,greaterThan(min(inputT,1.-inputT),vec3(0.)));
                        flag33=mix(bvec3(false),flag33,lessThan(e33*obsT,vec3(0.)));'''+eq+'''
                        share33='''+share+''';
                        dT=mix(dT,share33,flag33);
                    }
                    '''+FIRST)
    return replace(src,SECOND,SECOND+'\n                    nextT=mix(nextT,share33,flag33);')

def laws(src):
    base=p.laws(src)['pinion']
    return dict(plum=src,**{k:change(base,k)for k in NAMES[1:]})

def sources():
    return {**p.sources(),**{k:sha(D/k)for k in ('pawl33.py','test_pawl33.py','PAWL33-PLAN.md',
      'evidence/pinion31_review.json','evidence/spike32.json')}}

harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=p.h.r.c.r.l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new output path required')
    record(*(Path(x).resolve() for x in sys.argv[1:]))
