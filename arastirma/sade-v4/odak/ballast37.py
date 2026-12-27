"""Check temporal support and response agreement before borrowing an edge slope."""
from pathlib import Path
from types import FunctionType
import sys
import numpy as np
import mast35 as m
from mast35 import D,sha,t,replace,NETS
from pinion31 import scale

NAMES=('plum','ballast','fender','mooring')
QUIET='if(!quiet29)continue;'
GAIN='gain29=g32; edge29=true; break;'
VALID="""
                        if(now_at(idx29).a<.999 || own_at(idx29).a>2./3.)continue;"""
RESIDUAL="""precise vec3 input37=pc.slot==0u?clamp(b.rgb,0.,1.):g_into;
                        precise vec3 scale37=input37*(1.-input37)+1./(255.*255.);
                        precise vec3 bias37=g_fresh-scale37*g32;
                        if(v4_abs(bias37)>.5/255.)continue;
                        """

def valid(k,i,f,j,d,confidence,age):
    if k not in NAMES[1:]:raise ValueError(k)
    gain=m.h.gain(j,d)
    if gain is None:return False
    history=confidence>=.999 and age<=2./3.
    compatible=np.max(np.abs(f-scale(i)*gain))<=.5/255.
    return bool((k=='fender' or history) and (k=='ballast' or compatible))

def change(src,k):
    if k not in NAMES[1:]:raise ValueError(k)
    if k!='fender':src=replace(src,QUIET,QUIET+VALID)
    if k!='ballast':src=replace(src,GAIN,RESIDUAL+GAIN)
    return src

def laws(src):
    root=m.laws(src)['davit']
    return dict(plum=src,**{k:change(root,k) for k in NAMES[1:]})

def sources():
    return {**m.sources(),**{k:sha(D/k)for k in ('BALLAST37-PLAN.md','ballast37.py','test_ballast37.py',
            'evidence/mast35_review.json','evidence/drift35a_review.json','evidence/fringe36.json')}}

harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=m.h.p.h.r.c.r.l.bind(NAMES,laws,harness,sources)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new output path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
