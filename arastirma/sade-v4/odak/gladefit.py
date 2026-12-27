"""Fit a shared brightness in available RGB room and a direction with nonnegative opponent dot product."""
import json,sys
from pathlib import Path
import numpy as np
from summary import D,read,sha,write
import crownfit as c
from sparsegrey import centre,scalar
from lockfit import margin,stages,tighten,STAGES
from tonalfit import stats

MODES=('unit','linear4','linear12','rational6','sqrt','square')
LEVELS=(7.46,7.43,7.38)
LABELS=('peak','spread')
def pins():
    return {**c.pins(),**{k:sha(D/k)for k in ('gladefit.py','test_gladefit.py','evidence/crownfit.json','evidence/wedgefit.json')}}
def opp(q):
    return q[...,[0,2]]-q[...,1:2]
def axis(x,q):
    u=centre(q-x)
    a,b=opp(q).T
    h=np.column_stack((a,-(a+b),b))
    dot=np.minimum(0.,(u*h).sum(1))
    length=(h*h).sum(1)
    w=u-h*(dot/np.maximum(length,1.e-20))[:,None]
    return np.where(((opp(w)*opp(u)).sum(1)>=0.)[:,None],w,0.)
def room(q,key):
    r=np.minimum(q,1.-q).min(1)*255.
    if key=='unit':return np.ones(len(q))
    if key.startswith('linear'):return np.minimum(r/float(key[6:]),1.)
    if key=='rational6':return r/(r+6.)
    if key=='sqrt':return np.minimum(1.,np.sqrt(r/14.))
    if key=='square':return np.square(np.minimum(1.,r/10.))
    raise KeyError(key)
def terms(x,q,scheme):
    return c.factors(x,q,scheme)

def block(m,z,u,ref):
    x,p,q,n1,n3=ref
    v=np.stack((n1-q,n3-q,x-q,p-q),axis=-1)
    a=m.T@v.mean(1)
    b=z.T@np.einsum('ij,ijk->ik',u,v)/3.
    cross=z.T@(z*(u*u).mean(1,keepdims=True))
    f=v.reshape(-1,4)
    zero=np.zeros((m.shape[1],z.shape[1]))
    return np.block([[m.T@m,zero,a],[zero.T,cross,b],[a.T,b.T,f.T@f/3.]])*(255.**2/len(q))
def trial(gram,banks,level):
    goal=np.asarray([level,14.03,1.94])
    limits=goal.copy()
    hist=[]
    for _ in range(12):
        try:sol=c.cone(gram,limits)
        except ValueError as error:
            hist.append(dict(passed=False,error=str(error),limits=limits.tolist()))
            break
        w=np.rint(np.array(sol['full'])*8192.)/8192.
        ms={k:[]for k in STAGES}
        diag=[]
        for m,z,u,ref in banks:
            x,p,q,n1,n3=ref
            d=(m@w[:16])[:,None]+u*(z@w[16:])[:,None]
            ys=stages(q,d)
            exact=(q==n3).all(1)
            def loss(y):
                return int((exact & ((opp(y)**2).sum(1)<(opp(q)**2).sum(1)-1.e-14)).sum())
            for k,y in zip(ms,ys,strict=True):ms[k].append(stats(y,x,q,n1,n3).tolist())
            diag.append(dict(exact=int(exact.sum()),loss=[loss(ys[i])for i in (0,1,5)],
                             modified=int(np.any(abs(ys[1]-ys[0])>1.e-10,axis=1).sum())))
        slack=margin(ms,goal[None,:])[0]
        hist.append(dict(**sol,measures=ms,weights=w.tolist(),diag=diag,slack=slack.tolist(),passed=bool(slack.min()>=0.)))
        if hist[-1]['passed']:break
        limits=tighten(limits,slack)
    return hist

def data(folder):
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    for label in c.sg.calibration.STYLES:
        ref=tuple(np.stack(c.sg.calibration.read(folder,label,paths))/255.)
        assert ref[0].shape==(373248,3)
        s=scalar(*ref[:3])
        yield np.column_stack([s[k] for k in c.groveplan.ACTIVE]),ref

def run(folder):
    p=pins()
    base=[(m,axis(r[0],r[2]),r) for m,r in data(folder)]
    result={}
    for label in LABELS:
        for mode in MODES:
            rows=[(m*room(r[2],mode)[:,None],terms(r[0],r[2],label),u,r)for m,u,r in base]
            gram=np.mean([block(*row) for row in rows],0)
            for level in LEVELS:
                hist=trial(gram,rows,level)
                tag=label+'/'+mode+'/'+str(level)
                result[tag]=dict(gram=gram.tolist(),history=hist)
                a=next(t for t in reversed(hist) if 'error' not in t)if any('error'not in t for t in hist)else None
                print(tag,len(hist),hist[-1]['passed'],np.round(a['slack'],5)if a else '-',
                      np.round(np.sqrt(np.mean(np.square(a['measures']['stored']),0)),5) if a else '-',flush=True)
    assert p==pins()
    return dict(pins=p,phase=0,tiles=96,experiments=result)

def verify(doc):
    assert doc['pins']==pins()and doc['phase']==0 and doc['tiles']==96
    assert len(doc['experiments'])==len(MODES)*len(LABELS)*len(LEVELS)
    for tag,r in doc['experiments'].items():
        label,mode,level=tag.split('/')
        assert label in LABELS and mode in MODES and float(level)in LEVELS
        target=np.array([float(level),14.03,1.94])
        limits=target.copy()
        for i,t in enumerate(r['history']):
            if 'error'in t:
                assert not t['passed']and i==len(r['history'])-1
                with np.testing.assert_raises(ValueError):c.cone(np.array(r['gram']),limits)
                continue
            w=np.array(t['weights'])
            assert np.array_equal(w,np.rint(np.array(t['full'])*8192.)/8192.)and w[16:].min()>=0.
            g=np.array(r['gram'])
            for j,f in enumerate((0,2,None,1)):
                a=np.r_[w,np.zeros(4) if f is None else -np.eye(4)[f]]
                assert abs(a@g@a-np.square(np.array(t['measures']['raw'])[:,j]).mean())<1.e-8
            v=margin(t['measures'],target[None,:])[0]
            np.testing.assert_allclose(v,t['slack'],atol=1.e-10,rtol=0.)
            assert t['passed']==bool(v.min()>=0.)
            assert all(x['loss'][0]==0 for x in t['diag'])
            limits=tighten(limits,v)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        write('gladefit',doc)
    verify(read('gladefit'))
