"""Isolate the history correction and trust-dependent term in the fixed line bank."""
from pathlib import Path
import numpy as np
import nullmodel

def batch(t):
    x,p,q,_,slot,_,past,trust,age,_=t
    def shape(v):return v[...,None] if np.ndim(v)==x.ndim-1 else v
    gap=1.-np.clip(shape(trust),0.,1.)
    actual=nullmodel.batch(t)
    nohistory=nullmodel.pic(x,p,q,slot=slot,past=past,age=shape(age),gap=gap,usable=False)
    centre=nullmodel.pic(x,p,q,slot=slot,usable=False)
    out=dict(actual)
    for group,suffix in ((nohistory,'_no_history'),(centre,'_centre')):
        out.update({n+suffix:z for n,z in group.items()})
    return out


def verify(doc,reference):
    names=reference['names']
    assert doc['names'][:6]==names
    for tag,row in doc['groups'].items():
        for code in ('raw','fp16_rgb8'):
            for ref in ('hue','empty'):
                old=reference['groups'][tag][code][ref]
                new=row[code][ref]
                for field in ('new_over1','new_over2','step_worse','new_peak','raw_over1_at_new'):
                    if field in old:assert old[field]==new[field][:6],(tag,field)
    assert doc['groups']['normal']['n']==192 and len(doc['names'])==14
    return {ref:{n:v for n,v in zip(doc['names'],doc['groups']['normal']['fp16_rgb8'][ref]['new_over1'],strict=True)}
            for ref in ('hue','empty')}

if __name__=='__main__':
    from summary import read
    if not __debug__:raise RuntimeError('Assertions required')
    print(verify(read('nullparts'),read('lines_nullspace')))
