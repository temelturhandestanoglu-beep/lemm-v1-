"""Test the two increments before reliable history exists. Keep Plum's late path intact."""
from pathlib import Path
from types import FunctionType
import sys
import wallcapture as wc
from summary import sha,D
from gaptrace import replace
NAMES=('plum','fresh','other','whole')
NETS=wc.NETS
MARKER='            // V4_ROUTE'
GATE='pc.strength_delta==1. && in_group() && !v4_valid && v4_gap==0. && g_new>0.'
FIRST="""                precise vec3 dP=earlyP-first;
                precise vec3 dQ=(earlyQ-o)-dP;
                o=clamp(o+(pc.slot==0u ? dP : dQ),0.,1.);
                if(pc.slot==0u) first=earlyP;"""


def laws(src):
    assert src.count(wc.END)==src.count(MARKER)==1
    def variant(body):
        prefix="""            if("""+GATE+""") {
                precise vec3 earlyP=clamp(g_first,0.,1.),earlyQ=clamp(g_both,0.,1.);
"""+body+"""
            }
"""
        return replace(src,MARKER,prefix+MARKER)
    return dict(plum=src,fresh=variant(FIRST),other=variant(FIRST.replace('pc.slot==0u','pc.slot==1u')),
                whole=variant('                first=earlyP; o=earlyQ;'))


def harness(src):
    fixture=wc.harness(src)
    return replace(replace(fixture,'plum plain full phase','plum fresh other whole'),
                   '"plum","plain","full","phase"','"plum","fresh","other","whole"')


def sources():
    return {**wc.sources(),**{k:sha(D/k)for k in ('EARLYCONTRAST-PLAN.md','earlycapture.py',
                      'test_earlycapture.py','evidence/wallcontrast.json','evidence/wallspan.json')}}


def bind():
    # Private fixture namespace. Never replace functions in the imported control module.
    env=dict(vars(wc),NAMES=NAMES,laws=laws,harness=harness,sources=sources)
    env['prepare']=FunctionType(wc.prepare.__code__,env)
    return FunctionType(wc.record.__code__,env)


record=bind()


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)!=3:raise SystemExit('old Orchard capture and new directory required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
