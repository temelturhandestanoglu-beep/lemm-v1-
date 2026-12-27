"""Staged sample reach and phase-aware age of a second response, with fixed center support."""
from types import FunctionType
from pathlib import Path
import sys
import relay25 as r
from relay25 import t,w,c,replace,NETS
from summary import D,sha
NAMES=('plum','cadence','reach','witness')


def position(x,y):
    if 0<=y<16:return y*34+9+x
    return 548+24*((y+9 if y<0 else y-7)&31)+x


def places(x,y):
    return [(-9,y),(24,y),(x,-9),(x,24),(-9,0),(-9,15),(24,0),(24,15),
            (0,-9),(15,-9),(0,24),(15,24)]


AT="""uint atL;
                            if(kL<=8)atL=g_place[kL];
                            else{
                                int xL0=int(locT.x), yL0=int(locT.y);
                                int idL=kL-9;
                                bool horL=(idL<2 || (idL>=4 && idL<8));
                                int edgeL=(idL<4?idL&1:(idL>>1)&1)==0?-9:24;
                                int cornerL=(idL&1)*15;
                                int uL=horL?edgeL:(idL<4?xL0:cornerL);
                                int yL=horL?(idL<4?yL0:cornerL):edgeL;
                                atL=7u*uint(int(line_at(yL))+uL);
                            }"""
PROOF="""if(pc.slot==0u){
                                    precise vec3 predictL=now_at(atL).rgb*(xT*(1.-xT)+floorT)/(xL*(1.-xL)+floorT);
                                    if(v4_abs(predictL-obsT)>.5/255.)continue;
                                }
                                """


def expand(src,k):
    assert k in NAMES[1:]
    src=replace(src,'(pc.slot==1u || aL==0.)','(pc.slot==1u || aL<=.75)')
    if k=='cadence':return src
    end=12 if k=='reach' else 20
    src=replace(src,'kL<=8;','kL<=(pc.slot==1u?8:'+str(end)+');')
    src=replace(src,'uint atL=g_place[kL];',AT)
    if k=='witness':src=replace(src,'closestL=dL;',PROOF+'closestL=dL;')
    return src


def laws(src):
    old=r.laws(src)['relay']
    return dict(plum=src,**{k:expand(old,k) for k in NAMES[1:]})


def sources():
    return {**r.sources(),**{k:sha(D/k)for k in ('REACH-PLAN.md','reach25.py','test_reach25.py',
                                                'evidence/relay25stats.json')}}


harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=FunctionType(w.bind.__code__,dict(vars(w),NAMES=NAMES,laws=laws,harness=harness,sources=sources))()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)!=3:raise SystemExit('Orchard capture path and new output directory required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
