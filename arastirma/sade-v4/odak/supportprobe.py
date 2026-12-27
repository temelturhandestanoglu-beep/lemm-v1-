"""Measure the response to one code and missing phases using the unchanged probe."""
from types import FunctionType
import sys
import numpy as np
from summary import D,read,write,sha
import gapprobe as original
import test_gapprobe
import supportmodel as model

NAMES=(*original.PARENTS,*model.PLAN)
LEVELS=original.LEVELS
bank=original.bank

def sources():
    files=('supportprobe.py','supportmodel.py','nullplan.py','evidence/sensitivity.json','supportplan.py',
           'evidence/supportfit.json','rgbprojection.py','evidence/gapprobe.json')
    return {**original.sources(),**{k:sha(D/k) for k in files}}

def evaluate(patches,past,slot,level):
    x,p,q=patches[:,:,1,1].transpose(1,0,2)
    opts=dict(slot=slot,past=past[slot],age=0.,gap=1.-level/100.,
              usable=level==100,change=0. if level==100 else -1.)
    new=model.pic(x,p,q,**opts)
    prior=original.old.nullmodel.pic(x,p,q,**opts)
    assert tuple(new)==NAMES[2:]
    if level in (100,0):
        for a,b in zip(NAMES[2:4],NAMES[4:]):np.testing.assert_array_equal(new[a],new[b])
    if level==100:
        for value in new.values():np.testing.assert_array_equal(value,prior['helium'])
    result=np.stack([prior[p]for p in NAMES[:2]]+list(new.values()),axis=1)
    assert result.dtype==np.float64 and np.isfinite(result).all() and result.min()>=0. and result.max()<=1.
    return result

def run():
    env=dict(vars(original),evaluate=evaluate,NAMES=NAMES)
    def measure(f,x):return FunctionType(f.__code__,env,f.__name__)(x)
    pins=sources()
    p=bank.samples()
    assert bank.digest(p)==bank.PIN
    x=p.astype(float)/1020.
    data=dict(inputs=pins,names=list(NAMES),trust=list(LEVELS),seed=bank.SEED,centres=bank.N,
              bank_sha256=bank.PIN,numpy=np.__version__,strength=3.,reference='V3',
              ordinary=measure(original.ordinary,x),single=measure(original.missing,x))
    assert pins==sources()
    return data

def check_partial(parts):
    assert set(parts)=={"all","dark","rest"}
    total=parts["all"]
    assert total["n"]==bank.N*6
    for key in ("n","stable","rgb_stable",*test_gapprobe.COUNTS):
        np.testing.assert_array_equal(total[key],np.add(parts["dark"][key],parts["rest"][key]))
    for key in ("raw_peak","rounded_peak"):
        np.testing.assert_array_equal(total[key],np.maximum(parts["dark"][key],parts["rest"][key]))
    for row in parts.values():
        assert 0<=row["rgb_stable"]<=row["stable"]<=row["n"]
        for key in test_gapprobe.METRICS:
            a=row[key]
            assert len(a)==len(NAMES)
        for j in range(len(NAMES)):
            assert 0<=row["new_rgb_stable"][j]<=min(row["new"][j],row["rgb_stable"])
            assert 0<=row["rounding_required"][j]<=row["new"][j]<=row["stable"]
            assert 0<=row["raw_over"][j]<=row["stable"]
            assert (row["new"][j]>0)==(row["rounded_peak"][j]>1)
            assert (row["raw_over"][j]>0)==(row["raw_peak"][j]>1.+1.e-10)


def check(doc):
    prior=read('gapprobe')
    test_gapprobe.verify(prior)
    assert doc['inputs']==sources() and doc['names']==list(NAMES)
    assert bank.PIN==bank.digest(bank.samples())==doc['bank_sha256']
    for k in ('trust','reference','strength','centres','seed'):assert doc[k]==prior[k]
    counts={}
    def same(a,b):
        if type(b)==dict:
            assert list(a)==list(b)
            for k,v in b.items():same(a[k],v)
        elif type(b)==list:assert a[:2]==b[:2] and len(a)==len(b)==6
        else:assert a==b
    for field in ('ordinary','single'):same(doc[field],prior[field])
    for tag,levels in doc['ordinary']['results'].items():
        assert levels['100']['0']==levels['100']['1']
        for k,slots in levels.items():
            for s,z in slots.items():counts[f'{tag}/{k}/{s}']=z
    for tag in ('0','1','phase_change'):counts['single/'+tag]=doc['single'][tag]
    for k,row in counts.items():
        if k.startswith('single/') or k.split('/')[1] in ('0','100'):
            test_gapprobe.check_parts(row,bank.N*(1 if k.endswith('phase_change')else 6))
        else:
            # A rejection term can only differ at partial confidence.
            # Check each model's complete counts separately; no equality expected across models.
            check_partial(row)
    return counts

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if '--rerun' in sys.argv:
        data=run()
        check(data)
        write('supportprobe',data)
    else:check(read('supportprobe'))
