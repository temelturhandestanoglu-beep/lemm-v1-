"""Identical brake analysis, include the pinned 35a capture in the fixed data bank."""
from types import FunctionType
import brakecheck34 as b
from summary import D,sha,read
from audit26 import save
from mast35 import NAMES

def report(root=b.ROOT):
    b.require(sha(D/'brakecheck34.py')=='87a0e5a10bb15127fb6b452046a5739da3a4ddb32382cf2c3556155e66fe93be','brake reader')
    tags=('33a','34a','35a')
    group='35a'
    b.require(read('harbor35a_score')['live']==['V3',*NAMES[1:]],'35a names')
    bank=FunctionType(b.bank.__code__,dict(vars(b),KEEP={**b.KEEP,group:NAMES[1:]}))
    collect=FunctionType(b.collect.__code__,dict(vars(b),bank=bank))
    doc=collect(tags[:2],root,None)
    doc['extension']=sha(D/'brakecheck35.py')
    prior=read('rudder34brake')
    for label,items in prior['totals'].items():
        for k,old in items.items():
            now=doc['totals'][label][k]
            b.require(set(now)==set(old)|set(NAMES[1:]),'method set')
            for n,v in old.items():b.require(v==now[n],(n,label,k))
    return doc

if __name__=='__main__':
    doc=report()
    save(D/'evidence/mast35brake.json',doc)
    for k in ('braking','dark_same'):
        for n,r in doc['totals']['all'][k].items():
            print(k,n,r['energy'],r['scene_jump'],r['also_clean'])
