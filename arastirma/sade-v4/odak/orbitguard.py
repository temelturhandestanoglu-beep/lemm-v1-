"""Keep the training inequalities hard while optimizing the clean-pair model."""
from pathlib import Path
import sys
import numpy as np
import orbitfit as o
from summary import D,sha,read,write
RESERVE=.002
LIMIT=6

def update(margin,e):
    return np.maximum(margin,np.max(e-e[0],axis=0))

def admit(success,errors):
    return bool(success and np.all(errors<0.))

def solve(H,F,w0,margin):
    T=np.eye(25)
    T[:16,:16]=np.linalg.inv(np.linalg.cholesky(H[0,:16,:16]).T)
    for j in range(16,24):T[j,j]=1./np.sqrt(max(1.e-10,H[0,j,j]))
    M=T.T@H@T
    R=T.T@(F/F[-1,-1])@T
    def cost(y):
        v=np.r_[y,1.]
        return v@R@v,2.*(R@v)[:-1]
    def con(y):
        v=np.r_[y,1.]
        return -RESERVE-margin-M@v@v
    def jac(y):
        return -2.*(M@np.r_[y,1.])[:,:-1]
    start=np.linalg.solve(T,np.r_[w0,1.])[:-1]
    b=[(None,None)]*16+[(0.,1./T[j,j])for j in range(16,24)]
    res=o.minimize(cost,start,method='SLSQP',jac=True,bounds=b,constraints=dict(type='ineq',fun=con,jac=jac),
                   options=dict(maxiter=500,ftol=1.e-10))
    w=np.rint((T[:-1,:-1]@res.x)*8192.)/8192.
    assert np.all((w[16:]>=0.)&(w[16:]<=1.))
    return w,dict(ok=bool(res.success),steps=int(res.nit),status=int(res.status),loss=float(res.fun),
                  slack=float(np.min(con(res.x))))

def inputs():
    return {**o.inputs(),**{k:sha(D/k)for k in ('orbitguard.py','test_orbitguard.py','evidence/orbitfit.json','ORBITGUARD-PLAN.md')}}

def study(refs=None,old=None):
    out={}
    b=np.array(read('stylepair')['reference'])
    x,p,q,z=o.synthetic(o.N,o.SEED)
    laws=read('orbitfit')['laws']
    for key,prior in laws.items():
        m,h=o.design(x,p,q,key)
        F=o.objective(m,h,z-q)
        synth=(m,h,q,z)
        A,labels=o.rt.a.sp.setup(np.asarray(prior['grams']),b,'no_loss')
        assert labels==prior['labels']
        if old is None:
            rows=[]
            for (m0,z0),r in refs:
                xx,pp,qq=r[:3]
                mg,hg=o.add(m0,z0,o.actions(pp-xx,qq-pp)[key])
                rows.append((mg,hg,r))
        start=prior['trials']['0.25'][-1]
        assert start['passed']
        w=np.array(start['w'])
        pad=update(np.zeros(len(A)),o.rt.a.errors(start['scores'],b))
        path=out[key]=[]
        for j in range(LIMIT):
            w,state=solve(A,F,w,pad)
            scores=o.assess(rows,w) if old is None else old[key][j]['scores']
            e=o.rt.a.errors(scores,b)
            v=np.r_[w,1.]
            np.testing.assert_allclose(A@v@v,e[0],atol=1.e-8,rtol=0.)
            result=o.evaluate(synth,w)
            np.testing.assert_allclose(result['raw']['rms']**2,v@F@v,atol=1.e-8,rtol=0.)
            ok=admit(state['ok'],e)
            path.append(dict(w=w.tolist(),margin=pad.tolist(),state=state,miss=int((e>=0.).sum()),passed=ok,
                             maximum=float(e.max()),scores=scores,results=result))
            if old is None:print(key,j,path[-1]['miss'],ok,float(e.max()),w[16],w[23],result['stored']['rms'],flush=True)
            if ok:break
            pad=update(pad,e)
    return dict(pins=inputs(),trials=out,phase=0,tiles=96,n=o.N,reserve=RESERVE)

def verify(doc):
    assert doc==study(old=doc['trials'])
    return True

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:
        src=[(o.base(*r[:3]),r)for _,r in o.rt.a.data(Path(sys.argv[1]))]
        write('orbitguard',study(src))
    assert verify(read('orbitguard'))
