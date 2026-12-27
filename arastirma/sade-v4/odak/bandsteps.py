"""One-code RGB perturbations of intermediate measurements on training regions only."""
from pathlib import Path
import json
import sys
import runpy
import numpy as np
from summary import read,write,sha,D
import calibration
import flowmodel,tonalmodel,bandmodel

quiet=runpy.run_path(str(D.parent/'koruma/quiet/quiet.py'))
NAMES=['V3','ochre','axial',*bandmodel.plans]

def sources():
    files=['bandmodel.py','bandbasis.py','bandplan.py','evidence/bandfit.json','bandsteps.py',
           'flowmodel.py','tonalmodel.py','tonaltrain.py','echomodel.py','jointmodel.py',
           'evidence/agreementfit.json','evidence/tonalfit.json','evidence/jointweights.json',
           'evidence/tonalanchor.json','../koruma/quiet/quiet.py']
    return {**calibration.sources(),**{f:sha(D/f)for f in files}}

def sample(folder):
    pins=json.loads((D.parent/'koruma/pins.json').read_text())
    samples=[]
    for style in calibration.STYLES:
        row=calibration.read(folder,style,pins)
        patches=[]
        for v in row[:3]:
            tile=v.reshape(32,108,108,3)
            block=tile.reshape(32,18,6,18,6,3).transpose(0,1,3,2,4,5)
            patches.append(block[:,:,:,2:5,2:5].reshape(-1,3,3,3))
        samples.append(patches)
    x,p,q=[np.concatenate(t) for t in zip(*samples)]
    assert x.shape==(31104,3,3,3)
    return x,p,q

def evaluate(x,p,q):
    # Assemble disjoint 3x3 neighbourhoods in a vertical strip. Only their centres
    # are scored. The V3 reference's ridge detector uses immediate X neighbours.
    a,b,c=(v.reshape(-1,3,3)/255. for v in (x,p,q))
    base=(c+quiet['boost'](a,b,c))[1::3,1]
    args=[v[1::3,1]for v in (a,b,c)]
    r={'V3':base,'ochre':tonalmodel.pic(*args)['ochre'],'axial':flowmodel.pic(*args)['axial'],
       **bandmodel.pic(*args)}
    assert list(r)==NAMES
    z=np.stack(list(r.values()),axis=1)
    assert np.isfinite(z).all() and z.min()>=0. and z.max()<=1.
    return z

def score(old,new):
    def opponent(z):
        return z[...,[0,2]]-z[...,1:2]
    def measure(a,b):
        return abs(opponent(b)-opponent(a)).max(-1)
    code=lambda x:np.rint(x.astype(np.float16).astype(float)*255.)
    raw=measure(old*255.,new*255.)
    rounded=measure(code(old),code(new))
    stable=rounded[:,:1]==0.
    step=stable&(rounded>1.)
    return dict(n=len(old),stable=int(stable.sum()),new=step.sum(0).tolist(),
                rounding_required=(step&(raw<=1.+1.e-10)).sum(0).tolist(),
                mean=raw.mean(0).tolist(),p99=np.percentile(raw,99,axis=0).tolist(),
                peak=raw.max(0).tolist(),rounded_peak=rounded.max(0).tolist())

def run(folder):
    x,p,q=sample(folder)
    old=evaluate(x,p,q)
    dark=x[:,1,1]@np.array([.25,.5,.25])<=.105*255.
    groups={}
    for tag,dp,dq in [('P',1,0),('Q',0,1),('PQ',1,1)]:
        rows=[]
        for chan in range(3):
            for change in [-1,1]:
                u,v=p.copy(),q.copy()
                u[:,1,1,chan]+=change*dp
                v[:,1,1,chan]+=change*dq
                ok=np.ones(len(x),dtype=bool)
                for w in (u,v):
                    k=w[:,1,1,chan]
                    ok&=(k>=0)&(k<=255)
                rows.append((old[ok],evaluate(x[ok],u[ok],v[ok]),dark[ok]))
        a,b,mask=(np.concatenate(v) for v in zip(*rows))
        for label,sel in [('all',np.ones_like(mask)),('dark',mask),('rest',~mask)]:
            r=groups[tag+'/'+label]=score(a[sel],b[sel])
            print(tag,label,r['n'],r['stable'],r['new'],r['rounding_required'],flush=True)
    return dict(inputs=sources(),names=NAMES,tiles=96,phase=0,pixels=len(x),groups=groups)

def verify(doc):
    assert doc['inputs']==sources() and doc['names']==NAMES
    assert (doc['tiles'],doc['phase'],doc['pixels'])==(96,0,31104)
    assert len(doc['groups'])==9 and list(doc['groups'])==[k+'/'+m for k in ('P','Q','PQ')for m in ('all','dark','rest')]
    for tag in ('P','Q','PQ'):
        a,b,c=(doc['groups'][tag+'/'+k] for k in ('all','dark','rest'))
        for k in ('n','stable','new','rounding_required'):
            np.testing.assert_array_equal(a[k],np.add(b[k],c[k]))
        for r in (a,b,c):
            assert 0<=r['stable']<=r['n']<=31104*6
            assert r['new'][0]==0
            for j in range(len(NAMES)):
                assert 0<=r['rounding_required'][j]<=r['new'][j]<=r['stable']
                assert 0<=r['mean'][j]<=r['peak'][j]
                assert 0<=r['p99'][j]<=r['peak'][j]

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('bandsteps',doc)
    verify(read('bandsteps'))
