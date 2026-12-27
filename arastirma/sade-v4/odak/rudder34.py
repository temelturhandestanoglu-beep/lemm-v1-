"""Separate current reprojected measurements from the age-driven estimate on moving surfaces."""
from pathlib import Path
from types import FunctionType
import sys
import numpy as np
import heddle32 as h
from heddle32 import D,t,NETS,replace,sha

NAMES=('plum','rudder','skeg','tiller')

def eligible(valid,used,change,gap,new,group=True,strength=3.):
    return bool(strength==3. and group and valid and used==1. and change<0. and gap==0. and new>0.)

def crossing(pair,wall):
    return bool(np.any(((pair>0)&(wall<=0))|((pair<1)&(wall>=1))))

WALL='if (pc.n == 2u && g_new > 0.0) {'
MIX='t = g_new * wall.one;'
LAST='if(passT==0u)first=valueT;else o=valueT;\n            }'
GATE="""bool measured34=pc.strength_delta==1. && in_group() && g_new>0. && v4_valid &&
                        g_used==1. && v4_gap==0. && v4_change<0.;
        """
LIMIT="""
            if(measured34){
                vec3 q34=clamp(g_both,0.,1.);
                bool lo34=any(mix(bvec3(false),greaterThan(q34,vec3(0.)),lessThanEqual(o,vec3(0.))));
                bool hi34=any(mix(bvec3(false),lessThan(q34,vec3(1.)),greaterThanEqual(o,vec3(1.))));
                if(lo34 || hi34){first=g_first;o=g_both;}
            }"""

def change(src,k):
    if k not in NAMES[1:]:raise ValueError(k)
    if k=='rudder':return replace(src,WALL,GATE+'if (pc.n == 2u && g_new > 0.0 && !measured34) {')
    src=replace(src,WALL,GATE+WALL)
    if k=='skeg':return replace(src,LAST,LAST+LIMIT)
    return replace(src,MIX,'t = measured34 ? 0. : g_new * wall.one;')

def laws(src):
    base=h.laws(src)['heddle']
    return dict(plum=src,**{k:change(base,k)for k in NAMES[1:]})

def sources():
    return {**h.sources(),**{k:sha(D/k)for k in ('rudder34.py','test_rudder34.py','RUDDER34-PLAN.md',
           'evidence/heddle32_review.json','evidence/brakeprobe33.json','BRAKEPHASE31.md')}}

harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=h.p.h.r.c.r.l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new output path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
