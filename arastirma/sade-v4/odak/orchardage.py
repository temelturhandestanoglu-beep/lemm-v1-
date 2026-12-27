"""Hold every RGB and past observation fixed. Vary the fresh-surface flag in isolation."""
import sys
import numpy as np
from summary import D,sha,read,write
import orchardprobe as cp
from orchardprobe import model,bank
import nullprobe as old

AGES=(0.,.5,1.)
GAPS=(0.,.25,.5,.75,1.)
NAMES=list(model.PLAN)
def pins():
    return {**cp.sources(),**{k:sha(D/k) for k in ('test_orchardage.py','orchardage.py','nullprobe.py')}}

def outputs(x,p,q,slot,gap,invalid=False):
    values={}
    f=q-p if slot else p-x
    for age in AGES:
        y=model.pic(x,p,q,slot=slot,age=age,gap=gap,past=f,usable=gap==0. and not invalid,change=0. if gap==0. else -1.)
        assert list(y)==NAMES
        values[age]=np.stack(list(y.values()),axis=1)
        assert np.isfinite(values[age]).all()
        np.testing.assert_array_equal(values[age][:,::2],values[0.][:,::2])
        if gap==1. or (gap==0. and not invalid):np.testing.assert_array_equal(values[age],values[0.])
    return values

def run():
    p=bank.samples()
    assert bank.digest(p)==bank.PIN
    pts=p.astype(float)/1020.
    v3=old.v3(pts)
    x,a,b=pts[:,:,1,1].transpose(1,0,2)
    dark=(x@[.25,.5,.25])<=.105
    out={}
    for gap in (*GAPS,None):
        label=gap
        if gap is None:gap=0.
        for slot in (0,1):
            result=outputs(x,a,b,slot,gap,label is None)
            for start,end in ((0.,.5),(.5,1.),(0.,1.)):
                tag=f'{label}/{slot}/{start}/{end}'
                u,v=result[start],result[end]
                measured=old.measure(v3,v3,u,v)
                t=old.tally([measured],dark)
                for mask,r in t.items():
                    ids=[j for j,_,_ in r.pop('worst')]
                    r['witness']=[dict(index=i,patch=p[i].tolist(),before=old.quant(u[i,j]).tolist(),
                        after=old.quant(v[i,j]).tolist(),v3=old.quant(v3[i]).tolist())for j,i in enumerate(ids)]
                out[tag]=t
    return dict(inputs=pins(),bank=bank.PIN,names=NAMES,strength=3.,cases=out)

def verify(doc):
    assert doc['inputs']==pins() and doc['bank']==bank.PIN and doc['names']==NAMES and doc['strength']==3.
    assert len(doc['cases'])==36
    p=bank.samples()
    assert bank.digest(p)==bank.PIN
    for gap in (*GAPS,None):
        label=gap
        if gap is None:gap=0.
        for slot in (0,1):
            for start,end in ((0.,.5),(.5,1.),(0.,1.)):
                t=doc['cases'][f'{label}/{slot}/{start}/{end}']
                for field in ('n','new','raw_over','rounding_required'):
                    np.testing.assert_array_equal(t['all'][field],np.add(t['dark'][field],t['rest'][field]))
                assert t['all']['n']==bank.N
                for group,row in t.items():
                    assert row['n']==row['stable']==row['rgb_stable'] and row['new']==row['new_rgb_stable']
                    assert len(row['witness'])==4
                    for j,w in enumerate(row['witness']):
                        np.testing.assert_array_equal(w['patch'],p[w['index']])
                        peak=old.delta(np.array(w['before']),np.array(w['after']))
                        assert peak==row['rounded_peak'][j] and (peak>1)==(row['new'][j]>0)
                        if j%2==0 or label in (0.,1.):assert peak==row['raw_peak'][j]==0.
                        assert 0<=row['rounding_required'][j]<=row['new'][j]<=row['n']
    return doc['cases']

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if '--rerun' in sys.argv:
        data=run()
        verify(data)
        write('orchardage',data)
    for k,r in verify(read('orchardage')).items():
        if k.endswith('/0.0/1.0'):print(k,r['all']['new'],r['all']['rounded_peak'])
