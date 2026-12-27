"""Only merge identical display calls. Rebuild original kernels to check source lineage."""
import sys
from pathlib import Path
from types import FunctionType
from hashlib import sha256
import reach25 as r
from reach25 import t,c,w,NETS
from postmerge25 import merge
from summary import D,read,sha

NAMES=('plum','span','joint','loop')
REF=dict(span=('transportstats','bridge'),joint=('reach25stats','witness'),loop=('reach25stats','witness'))


def laws(src):
    old=t.laws(src)['bridge']
    relay=r.r.laws(src)['relay']
    witness=r.expand(relay,'witness')
    for key,code in [('span',old),('joint',witness)]:
        family,name=REF[key]
        assert sha256(code.encode()).hexdigest()==read(family)['capture']['generated'][name+'/v.comp']
    return dict(plum=src,span=merge(old),joint=r.expand(merge(relay),'witness'),
                loop=r.expand(merge(relay,compact=True),'witness'))


def sources():
    return {**r.sources(),**{k:sha(D/k)for k in ('POSTMERGE-PLAN.md','postmerge25.py','test_postmerge25.py',
                        'shared25.py','test_shared25.py','evidence/reach25stats.json')}}


harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=FunctionType(w.bind.__code__,dict(vars(w),NAMES=NAMES,laws=laws,harness=harness,sources=sources))()


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)!=3:raise SystemExit('Orchard capture path and new output directory required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
