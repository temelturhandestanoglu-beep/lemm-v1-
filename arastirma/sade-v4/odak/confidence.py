"""Rank partial-history contamination on the frozen paired scenes. No decision threshold."""
import sys,hashlib
from itertools import product
import numpy as np
from summary import D,E,sha,read,write
import driftwall as dw
import supportmodel as model

G=dw.G
KEYS=('gap','identity','learned','same_slot','image_delta','phase_residual')
def auc(label,v):
    if v.shape!=label.shape or not np.isfinite(v).all() or not label.any() or label.all():
        raise ValueError("need both classes and finite scores")
    low=np.sort(v[~label])
    high=v[label]
    return float((np.searchsorted(low,high,'left')+np.searchsorted(low,high,'right')).sum())/(2*len(low)*len(high))

def paired(exact,late):
    assert exact.shape==late.shape and len(late)>0 and np.isfinite([exact,late]).all()
    hi=int(np.sum(late>exact))
    tie=int(np.sum(late==exact))
    return dict(higher=hi,tied=tie,lower=len(late)-hi-tie,score=(hi+.5*tie)/len(late))

def observe(t,mask,prev):
    x,p,q,_,slot,_,past,trust,_,mv=t
    x,p,q,past=[a[mask] for a in (x,p,q,past)]
    a,b=p-x,q-p
    f,r=(b,a) if slot else (a,b)
    c=trust[mask,None]
    assert ((c>0.)&(c<1.)).all()
    g=1.-c
    def sq(v):return (v*v).sum(-1,keepdims=True)
    scores=[g]
    for key,pred in [('identity',f),('learned',model.estimate(x,f,slot))]:
        e=(r-(.6*g)*f)-(1.-g)*pred
        v,w=model.VAR[slot][key]
        noise=3.*(v+.25)/255.**2+w*sq(f)
        gate=((4.*g)*(1.-g))*(sq(e)/(sq(e)+noise))
        np.testing.assert_allclose(model.correction(f,r,pred,g,(v,w)),g*(pred-.6*f)-gate*e,atol=1.e-15,rtol=0.)
        scores.append(gate)
    # The old slot can have been attenuated during an earlier step. The last
    # two terms are probes, not inputs guaranteed to be available to a shader.
    scores.extend((sq(f-past/c),sq(x-dw.V.warp(prev,mv)[mask]),sq(e/c)))
    return np.concatenate(scores,axis=1)

def run_case(geometry,op,phase,guide,models,case):
    images,guides,zones,groups,d=geometry
    frames=images['event']
    state=None
    digest=hashlib.sha256()
    z=[]
    for i,(image,mv,trust) in enumerate(zip(frames,guides['event'][guide],d['trust'],strict=True)):
        t,state,_=dw.C.prepare(image,op,(phase+i)%2,mv,trust,state,models.q)
        digest.update(dw.V.digest(t))
        mask=zones['partial'][i]
        if mask.any():
            assert i>=G.WARM
            z.append(observe(t,mask,frames[i-1]))
    assert digest.hexdigest()==case['inputs']
    z=np.vstack(z)
    partial=zones['partial']
    wrong=groups[guide]['wrong'][partial]
    assert np.array_equal(wrong,d['wrong_mass'][guide][partial]>G.EPS)
    late=zones['late_only'][partial]
    assert np.all(wrong[late]==(guide=='late')) and len(wrong)==len(z)
    return z,wrong,late

def record(z,y):
    return {k:auc(y,v) for k,v in zip(KEYS,z.T,strict=True)}

def run():
    doc=read('driftwall')
    assert doc['scene']==G.check() and doc['sha256']==dw.sources()
    models=dw.load(controls_only=True)
    cases={}
    values=[]
    targets=[]
    pairs={k:[]for k in G.GUIDES}
    for (w,h),r in product(G.SIZES,G.RATES):
        geo=G.layers(w,h,r)
        for op,phase,guide in product(G.NETWORKS,G.PHASES,G.GUIDES):
            key=f'{w}x{h}/{r}/{op}/{phase}/{guide}'
            z,y,late=run_case(geo,op,phase,guide,models,doc['cases'][key])
            pairs[guide].append(z[late])
            cases[key]=record(z,y)
            values.append(z)
            targets.append(y)
    assert list(cases)==list(doc['cases'])
    z,y=np.vstack(values),np.concatenate(targets)
    assert len(y)==doc['scene']['counts']['partial']==203168
    assert int(y.sum())==sum(g['wrong'] for g in doc['scene']['by_guide'].values())==52024
    a,b=(np.vstack(pairs[k])for k in ('exact','late'))
    assert len(a)==len(b)==doc['scene']['counts']['late_only']//2==9856
    assert np.array_equal(a[:,0],b[:,0])
    pooled=record(z,y)
    levels={}
    for c in G.LEVELS[1:-1]:
        m=z[:,0]==1.-c
        levels[str(c)]=record(z[m],y[m])
        assert levels[str(c)]['gap']==.5
    scores={}
    for j,k in enumerate(KEYS):
        worst=min(cases,key=lambda s:cases[s][k])
        scores[k]=dict(pooled=pooled[k],mean=float(np.mean([v[k]for v in cases.values()])),
            worst=worst,minimum=cases[worst][k],paired=paired(a[:,j],b[:,j]))
    inputs={k:sha(D/k)for k in ('confidence.py','evidence/driftwall.json','supportplan.py','evidence/supportfit.json')}
    return dict(inputs=inputs,partial=len(y),wrong=int(y.sum()),pairs=len(a),
                scores=scores,levels=levels,cases=cases)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    doc=run()
    if '--record' in sys.argv:write('confidence',doc)
    else:assert doc==read('confidence')
    for k,v in doc['scores'].items():print(k,v)
