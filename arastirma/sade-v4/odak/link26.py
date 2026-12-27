"""Test conditional pairing of the current response and an existing local estimate."""
import numpy as np
from pathlib import Path
from types import FunctionType
import sys
import ridge26 as r
from ridge26 import t,NETS,D,sha,replace
NAMES=('plum','link','couple','oath')
FLAG='bool goT=false,flatR26=false;'
START='const Told wall = wall_here();'
END='more = g_new * mix(0.25 * shown[1], pc.slot == 0u ? its : own, known);'
LAST='if(!goT && pc.strength_delta==1. && in_group() && v4_gap==0. && g_new>0.'


def accept(k,p,h,used,a,f):
    s=max(0.,np.dot(a,f))+3./(255.**2)
    u=s/(s+np.dot(a-f,a-f))
    if k=='oath':return bool(p*h*u*(1.-used)>(1.-p)+p*used)
    return min(p,h,u)>.5 and used<1.


def model(src,k):
    cond='p26*wall.known*u26*(1.-g_used)>(1.-p26)+p26*g_used' if k=='oath'else 'min(min(p26,wall.known),u26)>.5 && g_used<1.'
    part='''
                if(pc.strength_delta==1. && in_group() && v4_gap==0. && !v4_valid){
                    precise vec3 mismatch26=wall.own-fresh;
                    precise float evidence26=max(0.,dot(wall.own,fresh))+3./(255.*255.);
                    precise float u26=evidence26/(evidence26+dot(mismatch26,mismatch26));
                    float p26=wall.pf;
                    pair26=RULE;
                }
                if(pair26){
                    shown[pc.slot]=OWN;
                    shown[other]=wall.its;
                }else{'''.replace('RULE',cond).replace('OWN','wall.own'if k=='couple'else'fresh')
    src=replace(src,FLAG,'bool goT=false,flatR26=false,pair26=false;')
    src=replace(src,START,START+part.rstrip())
    src=replace(src,END,END+'\n                }')
    return replace(src,LAST,LAST.replace('!goT &&','!goT && !pair26 &&'))


def laws(src):
    base=r.laws(src)['keel']
    return dict(plum=src,**{k:model(base,k)for k in NAMES[1:]})


def sources():
    return {**r.sources(),**{k:sha(D/k)for k in ('LINK26-PLAN.md','link26.py','test_link26.py',
             'evidence/ridge26stats.json','evidence/wireprobe26.json')}}


harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=r.l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new output path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
