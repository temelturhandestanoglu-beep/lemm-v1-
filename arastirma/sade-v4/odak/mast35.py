"""Fuse a centre-only directional solver with the measured edge law in one program."""
from pathlib import Path
from types import FunctionType
import sys
import numpy as np
import pawl33 as m
import rudder34 as r
from rudder34 import D,sha,h,replace,t,NETS

NAMES=('plum','mast','davit','cleat')
OLD='share33=(.5*(obsT+e33));'
OBS='share33=now_at(g_place[0]).a>0. ? (.5*(obsT+e33)) : obsT;'
MATCH="""
            if(measured34){
                precise vec3 a35=clamp(g_first,0.,1.)-first;
                precise vec3 b35=clamp(g_both,0.,1.)-o;
                precise vec2 du35=a35.rb-a35.gg,dv35=b35.rb-b35.gg;
                precise vec2 spread35=max(max(abs(du35),abs(dv35)),abs(dv35-du35));
                if(max(spread35.x,spread35.y)<=.5/255.){first=g_first;o=g_both;}
            }"""

def coherent(a,b):
    def opp(v):return v[[0,2]]-v[1]
    u,v=opp(a),opp(b)
    return bool(np.max(np.abs([u,v,v-u]))<=.5/255.)

def share(k,tau,e,f):
    if k not in NAMES[1:]:raise ValueError(k)
    return (e+f)*.5 if tau>0 and k!='mast' else f

def apply(src,k):
    if k not in NAMES[1:]:raise ValueError(k)
    if k=='mast':return m.change(src,'pawl')
    src=replace(m.change(src,'axle'),OLD,OBS)
    if k=='cleat':
        src=replace(src,r.WALL,r.GATE+r.WALL)
        src=replace(src,r.LAST,r.LAST+MATCH)
    return src

def laws(src):
    base=h.laws(src)['heddle']
    return dict(plum=src,**{k:apply(base,k)for k in NAMES[1:]})

def sources():
    return {**m.sources(),**r.sources(),**{k:sha(D/k)for k in ('MAST35-PLAN.md','mast35.py','test_mast35.py',
         'evidence/pawl33_review.json','evidence/rudder34_review.json','evidence/halocheck33.json','RESEARCH33.md')}}

harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=h.p.h.r.c.r.l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new output path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
