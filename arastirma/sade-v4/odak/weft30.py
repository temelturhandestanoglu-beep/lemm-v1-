"""Isolate forward and inverse response reconstruction inside the original early mask."""
from pathlib import Path
from types import FunctionType
import sys
import plait29 as p
from plait29 import D,NETS,sha,replace,t

NAMES=('plum','weft','warp','purl')
SLOTS={'weft':(0,1),'warp':(0,),'purl':(1,)}
BROAD=p.START.replace('!v4_valid','(!v4_valid || g_here>0.)')

def change(src,k):
    if k not in SLOTS:raise ValueError(k)
    q=replace(p.change(src,'plait'),BROAD,p.START)
    q=replace(q,'}else if(!v4_valid && v4_gap==0.){','}else{')
    if len(SLOTS[k])==1:
        q=replace(q,'edge29=g_here>0.',f'edge29=pc.slot=={SLOTS[k][0]}u && g_here>0.')
    return q

def laws(src):
    base=p.h.laws(src)['shuttle']
    return dict(plum=src,**{k:change(base,k)for k in SLOTS})

def sources():
    return {**p.sources(),**{k:sha(D/k)for k in ('WEFT30-PLAN.md','weft30.py','test_weft30.py',
          'dyeprobe29.py','evidence/dyeprobe29.json')}}

harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=p.h.r.c.r.l.bind(NAMES,laws,harness,sources)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new output path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
