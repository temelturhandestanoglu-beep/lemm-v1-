"""Training-only counterfactual. Keep all measured bounds and both rejection decisions."""
from types import FunctionType,SimpleNamespace
from pathlib import Path
import numpy as np
import sys
from summary import D,sha,read,write
import sensitivity_end as base
import rgbprojection as rgb
from nullplan import dims


def sources():
    return {**base.inputs(),**{k:sha(D/k)for k in ('projectiontest.py','rgbprojection.py','nullplan.py',
                                                  'evidence/sensitivity_end.json')}}

def run(folder):
    # Reuse the exact pixel and one-code perturbation loop in a separate scope.
    old=read('sensitivity_end')
    assert base.summarize(old)==old['summary']
    def selected(doc):
        return {f'mixed/{k}':doc['modes']['mixed']['fits'][str(k)][-1]for k in dims.values()}
    lib=SimpleNamespace(**{**vars(base.s),'limit':rgb.protect})
    trial=FunctionType(base.run.__code__,{**vars(base),'s':lib,'selected':selected,'inputs':sources})
    return trial(folder)


def verify(doc):
    old=read('sensitivity_end')
    assert doc['inputs']==sources() and doc['names']==[f'mixed/{k}'for k in dims.values()]
    assert doc['tiles']==96 and doc['phase']==0 and set(doc['runs'])==set(old['runs'])
    for style,group in doc['runs'].items():
        ref=old['runs'][style]
        assert all(group[k]==ref[k] for k in ('n','stable','interior'))
        for j,key in enumerate(doc['names']):
            for field in ('pre','prelight','pre_new','raw_gt1','prelight_gt1'):
                i=old['names'].index(key)
                np.testing.assert_allclose(group['totals'][field][j],ref['totals'][field][i],atol=1.e-8,rtol=1.e-10)
    r=doc['runs'].values()
    rms=255.*np.sqrt(sum(np.array(v['squares']) for v in r)/(3*1119744))
    result={}
    for j,n in enumerate(dims):
        total=lambda k:sum(v['totals'][k][j]for v in r)
        post=float(np.sqrt(total('post')/old['summary']['comparisons']))
        assert post<1.e-12
        passed=bool((base.s.SIGN*(rms[j,:3]-base.s.GOAL)>=0.).all())
        result[n]=dict(rms=rms[j].tolist(),post=post,new=int(total('new')),passed=passed)
    return result

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:
        doc=run(Path(sys.argv[1]))
        doc['summary']=verify(doc)
        write('projectiontest',doc)
    doc=read('projectiontest')
    assert doc['summary']==verify(doc)
    print(doc['summary'])
