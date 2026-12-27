"""Bound the single-channel response of a reflection carried by two RGB increments."""
import sys
from pathlib import Path
import numpy as np
import orbitguard as g
from summary import D,sha,read,write
o=g.o
L1=(1.+np.sqrt(5.))/2.
L2=(1.+np.sqrt(17.))/2.
CASES=('zero','free','low','high')
FLOOR=dict(zip(CASES,(0.,0.,1./32.,1./16.),strict=True))
SCALE=8192.
TAU=3./255.**2


def dot(a,b):
    return np.sum(a*b,axis=-1,keepdims=True)


def mirror(a,b):
    bb=dot(b,b)
    return (2.*dot(a,b)*b-bb*a)/(dot(a,a)+bb+TAU)


def tangent(a,b,da,db):
    n=2.*(dot(da,b)+dot(a,db))*b+2.*dot(a,b)*db-2.*dot(b,db)*a-dot(b,b)*da
    return (n-2.*(dot(a,da)+dot(b,db))*mirror(a,b))/(dot(a,a)+dot(b,b)+TAU)


def design(x,p,q):
    a=p-x
    c=mirror(a,q-p)
    m,z=o.base(x,p,q)
    v=-o.rt.a.sprigfit.segments(a+(q-x),'signed')
    mean=c.mean(1,keepdims=True)
    return np.column_stack((m,mean)), np.concatenate((z,v-v.mean(1,keepdims=True),(c-mean)[...,None]),axis=2)


def output(m,h,w):
    return (m@w[:17])[:,None]+h@w[17:]


def margins(w):
    u,k,r=w[17:23],w[23:29],np.sqrt(2.)*w[29]
    return np.array([1.-np.max(abs(u[:,None]-k))-L1*r, k.min()-r, u.min()-L2*r])


def valid(w):
    w=np.asarray(w)
    return bool(w.shape==(30,) and np.isfinite(w).all() and (w[16:]>=0.).all() and
                (w[16:]<=1.).all() and (margins(w)>=0.).all())


def linear():
    # A y + b >= 0.  Both signs for the P motion and all pairs of segments.
    e=np.eye(30)
    r=e[-1]*np.sqrt(2.)
    rows=[sign*(u-k)-L1*r for u in e[17:23] for k in e[23:29] for sign in (-1.,1.)]
    return np.vstack((rows,e[23:29]-r,e[17:23]-L2*r)),np.r_[np.ones(72),np.zeros(12)]


def solve(key,H,F,w0,pad):
    T=np.eye(31)
    T[:16,:16]=np.linalg.inv(np.linalg.cholesky(H[0,:16,:16]).T)
    for j in range(16,30):
        T[j,j]=1./np.sqrt(max(1.e-10,H[0,j,j]))
    M=T.T@H@T
    R=T.T@(F/F[-1,-1])@T
    a,b=linear()
    a=a@T[:-1,:-1]
    if key!='zero':
        b-=4./SCALE
    def cost(y):
        v=np.r_[y,1.]
        return v@R@v,2.*(R@v)[:-1]
    def con(y):
        v=np.r_[y,1.]
        return np.r_[-g.RESERVE-pad-M@v@v,a@y+b]
    def jac(y):
        return np.vstack((-2.*(M@np.r_[y,1.])[:,:-1],a))
    bounds=[(None,None)]*16+[(0.,1./T[j,j]) for j in range(16,29)]
    bounds.append((FLOOR[key]/T[29,29],(0. if key=='zero' else 1./T[29,29])))
    start=np.linalg.solve(T,np.r_[w0,1.])[:-1]
    start[-1]=max(start[-1],bounds[-1][0])
    res=o.minimize(cost,start,method='SLSQP',jac=True,bounds=bounds,
                   constraints=dict(type='ineq',fun=con,jac=jac),options=dict(maxiter=500,ftol=1.e-10))
    w=np.rint((T[:-1,:-1]@res.x)*SCALE)/SCALE
    return w,dict(ok=bool(res.success),steps=int(res.nit),status=int(res.status),
                  loss=float(res.fun),slack=float(np.min(con(res.x))))


def select(trials):
    choices={k:r[-1]['results']['stored']['rms']for k,r in trials.items()
             if r[-1]['passed']and r[-1]['w'][-1]>0.}
    return min(choices,key=choices.get) if choices else None


def inputs():
    return {**g.inputs(),**{f:sha(D/f)for f in ('ORBITBAND-PLAN.md','orbitband.py','test_orbitband.py',
                 'evidence/orbitguard.json','evidence/guardprobe.json')}}


def study(folder=None,old=None):
    x,p,q,z=o.synthetic(o.N,o.SEED)
    m,h=design(x,p,q)
    F=o.rt.a.block(m,h,(x,p,q,z,z))
    F=F[:31,:31].copy()
    F[:-1,-1]*=-1.
    F[-1,:-1]*=-1.
    ref=np.array(read('stylepair')['reference'])
    if old is None:
        rows=[(*design(*r[:3]),r) for _,r in o.rt.a.data(folder)]
        assert len(rows)==3 and all(len(row[0])==32*108**2 for row in rows)
        grams=np.stack([o.rt.a.block(*row)for row in rows])
    else:
        grams=np.asarray(old['grams'])
    assert grams.shape==(3,34,34) and np.linalg.eigvalsh(grams).min()>-1.e-8
    A,labels=o.rt.a.sp.setup(grams,ref,'no_loss')
    assert A.shape==(15,31,31)
    start=read('regiontail')['trials']['single/0'][-1]['w']
    init=np.r_[start[:16],0.,start[16:],np.zeros(7)]
    trials={}
    for key in CASES:
        w=init.copy()
        pad=np.zeros(15)
        path=trials[key]=[]
        for j in range(g.LIMIT):
            w,state=solve(key,A,F,w,pad)
            scores=o.assess(rows,w) if old is None else old['trials'][key][j]['scores']
            e=o.rt.a.errors(scores,ref)
            assert e.shape==(7,15)
            v=np.r_[w,1.]
            np.testing.assert_allclose(A@v@v,e[0],atol=1.e-8,rtol=0.)
            out=o.evaluate((m,h,q,z),w)
            np.testing.assert_allclose(out['raw']['rms']**2,v@F@v,atol=1.e-8,rtol=0.)
            cap=valid(w) and w[-1]>=FLOOR[key] and (key!='zero' or w[-1]==0.)
            ok=bool(cap and g.admit(state['ok'],e))
            path.append(dict(w=w.tolist(),state=state,miss=int((e>=0.).sum()),maximum=float(e.max()),
                    margin=pad.tolist(),bounds=margins(w).tolist(),bounded=bool(cap),passed=ok,
                    scores=scores,results=out))
            if old is None:
                print(key,j,state['status'],ok,path[-1]['miss'],e.max(),w[-1],out['stored']['rms'],flush=True)
            if ok:break
            pad=g.update(pad,e)
    return dict(pins=inputs(),phase=0,tiles=96,seed=o.SEED,n=o.N,grams=grams.tolist(),labels=labels,
                trials=trials,selection=select(trials))


def verify(doc):
    assert doc==study(old=doc)
    return True


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        d=study(Path(sys.argv[1]))
        assert verify(d)
        write('orbitband',d)
    elif len(sys.argv)>1:raise SystemExit('Use one data directory')
    assert verify(read('orbitband'))
