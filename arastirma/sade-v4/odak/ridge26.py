"""Measure center-only transport against paired response evidence on non-flat surfaces."""
from pathlib import Path
from types import FunctionType
import sys
import finite26 as f
from finite26 import l,replace,D,sha,NETS,t
NAMES=('plum','keel','ridge','spoke')


def gates(k,flat,confidence,second,difference):
    known=second and confidence>=.999
    use=flat or known or k!='keel'
    search=not known and ((flat and difference<=1./255.+1./1024.)or (k=='spoke'and difference==0.))
    return use,search


def route(src,k):
    if k not in NAMES[1:]:raise ValueError(k)
    src=replace(src,'bool goT=false;', 'bool goT=false,flatR26=false;')
    src=replace(src,'goT=(all(equal(b.rgb,colour_at(posT-1u)))',
                    'flatR26=(all(equal(b.rgb,colour_at(posT-1u)))')
    end='line_at(int(locT.y)+1)+locT.x))));'
    use='flatR26 || (pc.slot==1u && now_at(g_place[0]).a>=.999)' if k=='keel' else 'true'
    src=replace(src,end,end+'\n            goT='+use+';')
    if k=='spoke':
        return replace(src,'vL.a>=.999 && dL<=','vL.a>=.999 && (flatR26 || dL==0.) && dL<=')
    return replace(src,'if(!trustT && true){','if(!trustT && flatR26){')


def laws(src):
    base=f.change(l.laws(src)['echo'],'tangent')
    return dict(plum=src,**{k:route(base,k)for k in NAMES[1:]})


def sources():
    return {**f.sources(),**{k:sha(D/k)for k in ('RIDGE26-PLAN.md','ridge26.py','test_ridge26.py',
              'evidence/structure26stats.json','evidence/finite26stats.json')}}


harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=l.bind(NAMES,laws,harness,sources)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new output path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
