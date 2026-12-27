"""Avoid identifying a colour response scale from clipped or uncertain inputs."""
from pathlib import Path
from types import FunctionType
import sys
import numpy as np
import shuttle28 as h
from shuttle28 import t,scale,sha,D,NETS,replace

NAMES=('plum','pinion','spindle','capstan')
H=.5/255.
OLD='    return any(greaterThan(abs(d),den)) ? d : prior;'

def project(k,i,z,d):
    if k not in NAMES[1:]:raise ValueError(k)
    den=scale(i)
    if np.any(np.abs(d)>den):return d
    v=d*scale(z)/den
    margin=0. if k=='pinion' else H
    safe=np.minimum(i,1.-i)>margin
    if k=='capstan':
        width=H*(np.abs(1.-2.*i)+H)
        safe=safe&(np.abs(v)*width<=H*(den-width))
    return np.where(safe,v,d)

def change(src,k):
    if k not in NAMES[1:]:raise ValueError(k)
    margin='0.' if k=='pinion' else '.5/255.'
    model='' if k!='capstan' else """
    precise vec3 width31=h31*(abs(1.-2.*i)+h31);
    pass31=mix(d,pass31,lessThanEqual(abs(prior)*width31,h31*(den-width31)));"""
    return replace(src,OLD,'''    const float h31='''+margin+''';
    precise vec3 pass31=mix(d,prior,greaterThan(min(i,1.-i),vec3(h31)));'''+model+'''
    return any(greaterThan(abs(d),den)) ? d : pass31;''')

def laws(src):
    base=h.laws(src)['shuttle']
    return dict(plum=src,**{k:change(base,k)for k in NAMES[1:]})

def sources():
    return {**h.sources(),**{k:sha(D/k)for k in ('pinion31.py','test_pinion31.py','PINION31-PLAN.md',
            'evidence/shuttle28stats.json','evidence/review28.json','evidence/weft30_review.json')}}

harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=h.r.c.r.l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
