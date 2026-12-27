"""Move the incremental colour law entirely to P with monotone one-dimensional slopes."""
import sys
from pathlib import Path
import numpy as np
import arborfit as a
from summary import D,read,write,sha
from arborfit import gp,fit,pool

MODES={'linear':(), 'soft':(3.,9.,24.,56.),'dark':(1.,3.,7.,15.),'signed':(-24.,-6.,0.,6.,24.)}
LEVELS=(7.46,7.43,7.38)
def sources():
    return {**a.sources(),**{f:sha(D/f) for f in ('sprigfit.py','test_sprigfit.py','evidence/arborstep.json')}}

def segments(v,key):
    t=MODES[key]
    if key=='signed':
        values=[np.minimum(v,k/255.)-min(0.,k/255.)for k in t]
        return np.diff(np.stack([np.zeros_like(v),*values,v],axis=-1),axis=-1)
    mag=abs(v)
    return np.sign(v)[...,None]*np.diff(np.stack([np.zeros_like(v),*[np.minimum(mag,k/255.)for k in t],mag],axis=-1),axis=-1)

def features(x,p,key):
    u=segments(p-x,key)
    return u-u.mean(1,keepdims=True)

def choose(g,lim):
    sol=a.gf.c.cone(g,lim)
    return np.rint(np.array(sol['full'])*8192.)/8192.

def run(folder):
    base=list(a.gf.data(folder))
    exp={}
    for mode in MODES:
        rows=[(m,features(r[0],r[1],mode),r)for m,r in base]
        g=np.mean([gp.block(*v)for v in rows],axis=0)
        trials={}
        for k in LEVELS:
            t=np.array([k,14.03,1.94])
            lim=t.copy()
            hist=trials[str(k)]=[]
            for i in range(10):
                try:w=choose(g,lim)
                except ValueError as exc:
                    hist.append(dict(reason=str(exc),passed=False))
                    break
                ms,loss=a.assess(rows,w)
                slack=fit.margin(ms,t[None,:])[0]
                valid=bool(w[16:].min()>=0. and w[16:].max()<=1.)
                hist.append(dict(weights=w.tolist(),measures=ms,loss=loss,slack=slack.tolist(),valid=valid,
                                 passed=bool(slack.min()>=0. and valid)))
                if hist[-1]['passed']or not valid:break
                lim=fit.tighten(lim,slack)
            print(mode,k,len(hist),hist[-1]['passed'],hist[-1]['reason'] if 'reason'in hist[-1]else
                  (pool(ms['projected']).round(5),w[16:].round(5),np.sum(loss,0)),flush=True)
        exp[mode]=dict(gram=g.tolist(),trials=trials)
    return dict(pins=sources(),phase=0,tiles=96,experiments=exp)

def verify(doc):
    assert doc['pins']==sources() and doc['phase']==0 and doc['tiles']==96
    assert tuple(doc['experiments'])==tuple(MODES)
    for key,row in doc['experiments'].items():
        g=np.asarray(row['gram'])
        assert tuple(map(float,row['trials']))==LEVELS
        for k,hist in row['trials'].items():
            goal=np.array([float(k),14.03,1.94])
            lim=goal.copy()
            for i,r in enumerate(hist):
                if 'reason'in r:
                    with np.testing.assert_raises(ValueError):choose(g,lim)
                    assert not r['passed'] and i==len(hist)-1
                    continue
                w=choose(g,lim)
                np.testing.assert_array_equal(w,r['weights'])
                ms=r['measures']
                for j,f in enumerate((0,2,None,1)):
                    v=np.r_[w,np.zeros(4)if f is None else -np.eye(4)[f]]
                    assert abs(v@g@v-pool(ms['raw'])[j]**2)<1.e-8
                slack=fit.margin(ms,goal[None,:])[0]
                np.testing.assert_allclose(slack,r['slack'],atol=1.e-10,rtol=0.)
                assert r['valid']==bool(w[16:].min()>=0. and w[16:].max()<=1.)
                assert r['passed']==bool(slack.min()>=0. and r['valid']) and (not r['passed'] or i==len(hist)-1)
                lim=fit.tighten(lim,slack)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    doc=run(Path(sys.argv[1]))if len(sys.argv)>1 else read('sprigfit')
    verify(doc)
    if len(sys.argv)>1:write('sprigfit',doc)
