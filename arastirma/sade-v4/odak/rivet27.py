"""Try agreement of successive first responses before trusting a reprojected second response."""
from pathlib import Path
from types import FunctionType
import sys
import crest26 as c
from crest26 import t,NETS,D,sha,replace
NAMES=('plum','rivet','latch','tenon')
FLAG='bool goT=false,flatR26=false;'
GATE='goT=crest26 || flatR26 || (pc.slot==1u && now_at(g_place[0]).a>=.999);'
LOOP='if(trustT)nextT=obsT;'


def use(k,slot,confidence,crest,age,error):
    return slot==0 and confidence>=.999 and (crest or k!='rivet') and (
        age<=2./3. if k=='tenon'else error<=.5/255.)


def change(src,k):
    gate='pc.slot==0u && now_at(g_place[0]).a>=.999'
    if k=='rivet':gate+=' && crest26'
    gate+=' && '+('g_here<=2./3.' if k=='tenon' else 'v4_abs(own_at(g_place[0]).rgb-g_fresh)<=.5/255.')
    src=replace(src,FLAG,'bool goT=false,flatR26=false,reuse27=false;')
    src=replace(src,GATE,'reuse27='+gate+';\n            goT=reuse27 || '+GATE[4:])
    return replace(src,LOOP,LOOP+'''
                    if(reuse27){
                        vec3 origin27,other27;
                        seen_at(g_place[0],origin27,other27);
                        nextT=other27;
                    }''')


def laws(src):
    base=c.laws(src)['filament']
    return dict(plum=src,**{k:change(base,k)for k in NAMES[1:]})


def sources():
    return {**c.sources(),**{k:sha(D/k)for k in ('RIVET27-PLAN.md','rivet27.py','test_rivet27.py',
             'evidence/crest26stats.json','evidence/wirejump27.json','evidence/selection27.json')}}


harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=c.r.l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new output path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
