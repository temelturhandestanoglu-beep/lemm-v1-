"""Counterparts in the shared and opposing directions of two independently observed increments."""
import sys
from pathlib import Path
import numpy as np
import gladefit as gf
from summary import D,read,sha,write
from tonalbound import projection
import lockfit as fit
from tonalfit import stats
from sparsegrey import centre

MODES=('net','joint','balance','split','shape')
LEVELS=(7.46,7.43,7.38)
def pins():
    return {**gf.pins(),**{k:sha(D/k) for k in ('gladepair.py','test_gladepair.py')}}
def colour(a,b,key):
    u,v=centre(a),centre(b)
    s,t=u+v,v-u
    energy=lambda x:(x*x).sum(1,keepdims=True)
    peak=lambda x:abs(x).max(1,keepdims=True)
    guard=lambda z:1.-(3./255.)/np.maximum(z,3./255.)
    if key=='net':
        g=guard(peak(a+b))
        power=energy(t)/(energy(s)+energy(t)+12./255.**2)
        return np.stack([g*s,g*t,(g*power)*s,(g*power)*t],axis=-1)
    g=guard(np.minimum(peak(a),peak(b)))
    z=energy(s)/(energy(s)+energy(t)+12./255.**2)
    w=(energy(a)-energy(b))/(energy(a)+energy(b)+12./255.**2)
    if key=='joint':return np.stack([g*s,g*t,(g*z)*s,(g*z)*t],axis=-1)
    if key=='balance':return np.stack([g*s,g*t,(g*z)*s,(g*z)*t,(g*w)*s,(g*w)*t],axis=-1)
    if key=='split':
        return np.stack([k for m in (u,v)for k in (g*m,(g*(energy(m)/(energy(m)+36./255.**2)))*m,(g*z)*m)],axis=-1)
    if key=='shape':
        rb=lambda x:(x[:,0:1]-x[:,2:3])*np.array([.5,0.,-.5])
        return np.stack([k for m in (u,v)for d in (rb(m),m-rb(m)) for k in (g*d,(g*z)*d,(g*w)*d)],axis=-1)
    raise KeyError(key)
def block(m,z,ref):
    x,p,q,n1,n3=ref
    v=np.stack((n1-q,n3-q,x-q,p-q),axis=-1)
    f=v.reshape(-1,4)
    a=m.T@v.mean(1)
    u=z.reshape(-1,z.shape[-1])
    zero=np.zeros((m.shape[1],u.shape[1]))
    b=u.T@f/3.
    return np.block([[m.T@m,zero,a],[zero.T,u.T@u/3.,b],[a.T,b.T,f.T@f/3.]])*(255.**2/len(q))
def output(m,z,w):
    return (m@w[:16])[:,None]+(z.reshape(-1,z.shape[-1])@w[16:]).reshape(-1,3)
def trial(g,entries,level):
    goal=np.array([level,14.03,1.94])
    limits=goal.copy()
    log=[]
    for i in range(12):
        try:sol=projection(g,list(range(len(g)-4)),limits)
        except ValueError as err:
            log.append(dict(reason=str(err),passed=False,limits=limits.tolist()))
            break
        w=np.rint(8192.*np.array(sol['weights']))/8192.
        ms={k:[]for k in fit.STAGES}
        details=[]
        for m,z,ref in entries:
            x,p,q,n1,n3=ref
            d=output(m,z,w)
            ys=fit.stages(q,d)
            for k,v in zip(ms,ys,strict=True):ms[k].append(stats(v,x,q,n1,n3).tolist())
            norm=lambda v:np.hypot(v[:,0]-v[:,1],v[:,2]-v[:,1])*255.
            exact=(q==n3).all(1)
            reduced=[norm(y)<norm(q)-1.e-9 for y in (ys[1],ys[5])]
            details.append(dict(exact=int(exact.sum()),lost=[int((v&exact).sum())for v in reduced],
                lower=[int(v.sum())for v in reduced]))
        slack=fit.margin(ms,goal[None,:])[0]
        log.append(dict(solution=sol,weights=w.tolist(),diag=details,measures=ms,slack=slack.tolist(),passed=bool(slack.min()>=0.)))
        if log[-1]['passed']:break
        limits=fit.tighten(limits,slack)
    return log

def pool(rows):return np.sqrt(np.square(rows).mean(0))
def run(folder):
    source=pins()
    rows=list(gf.data(folder))
    exp={}
    for key in MODES:
        basis=[(m,colour(r[1]-r[0],r[2]-r[1],key),r) for m,r in rows]
        g=np.mean([block(*z) for z in basis],axis=0)
        for level in LEVELS:
            hist=trial(g,basis,level)
            exp[key+'/'+str(level)]=dict(gram=g.tolist(),history=hist)
            t=hist[-1]
            if 'reason' in t:print(key,level,'infeasible',flush=True)
            else:print(key,level,len(hist),t['passed'],pool(t['measures']['projected']).round(5),
                [sum(z['lost'][j]for z in t['diag'])for j in (0,1)],flush=True)
    assert source==pins()
    return dict(pins=source,phase=0,tiles=96,experiments=exp)

def verify(doc):
    assert doc['pins']==pins()and doc['phase']==0 and doc['tiles']==96
    assert len(doc['experiments'])==len(MODES)*len(LEVELS)
    for tag,d in doc['experiments'].items():
        law,lv=tag.split('/')
        assert law in MODES and float(lv)in LEVELS
        target=np.asarray([float(lv),14.03,1.94])
        lim=target.copy()
        g=np.asarray(d['gram'])
        for a in d['history']:
            if 'reason'in a:
                with np.testing.assert_raises(ValueError):projection(g,list(range(len(g)-4)),lim)
                assert not a['passed']
                break
            sol=projection(g,list(range(len(g)-4)),lim)
            w=np.rint(8192.*np.asarray(sol['weights']))/8192.
            np.testing.assert_array_equal(w,a['weights'])
            ms=a['measures']
            for j,f in enumerate((0,2,None,1)):
                v=np.r_[w,np.zeros(4)if f is None else -np.eye(4)[f]]
                assert abs(v@g@v-pool(ms['raw'])[j]**2)<1.e-8
            s=fit.margin(ms,target[None,:])[0]
            np.testing.assert_allclose(s,a['slack'],rtol=0.,atol=1.e-10)
            assert bool(s.min()>=0.)==a['passed']
            lim=fit.tighten(lim,s)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('gladepair',doc)
    else:verify(read('gladepair'))
