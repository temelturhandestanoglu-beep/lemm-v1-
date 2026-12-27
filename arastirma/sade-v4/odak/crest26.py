"""Per-channel partial order of axial taps determines recoverable positive ridges."""
import numpy as np
import sys
from pathlib import Path
from types import FunctionType
import ridge26 as r
from ridge26 import t,NETS,D,sha,replace
NAMES=('plum','pike','crest','filament')


def applies(x,neighbours,k):
    if not (neighbours<=x).all():return False
    flags=(neighbours.astype(float)*(2 if k=='filament'else 1)<x).all(1)
    return bool(flags.reshape(2,2).all(1).any()if k=='pike'else flags.any())


def model(src,k):
    a=src.index('flatR26=(all(equal(b.rgb,colour_at(posT-1u)))')
    b=src.index('goT=flatR26 ||',a)
    assert src[a:b].count('colour_at(')==4
    ops=['posT-1u','posT+1u','line_at(int(locT.y)-1)+locT.x','line_at(int(locT.y)+1)+locT.x']
    lines=['vec3 q%dC=colour_at(%s);'%(j,op)for j,op in enumerate(ops)]
    lines+=['vec3 highC=max(max(q0C,q1C),max(q2C,q3C)),lowC=min(min(q0C,q1C),min(q2C,q3C));',
            'flatR26=all(equal(lowC,b.rgb)) && all(equal(highC,b.rgb));']
    tests=['all(lessThan(%sq%dC,b.rgb))'%('2.*'if k=='filament'else'',i) for i in range(4)]
    selected=' || '.join(tests) if k!='pike'else '(%s && %s) || (%s && %s)'%tuple(tests)
    lines+=['bool crest26=all(lessThanEqual(highC,b.rgb)) && ('+selected+');']
    return src[:a]+'\n            '.join(lines)+'\n            goT=crest26 || '+src[b+4:]


def laws(src):
    base=r.laws(src)['keel']
    return dict(plum=src,**{k:model(base,k)for k in NAMES[1:]})


def sources():
    return {**r.sources(),**{k:sha(D/k)for k in ('CREST26-PLAN.md','crest26.py','test_crest26.py',
             'evidence/ridge26stats.json','evidence/rb26b_matrix.json')}}


harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=r.l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new output path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
