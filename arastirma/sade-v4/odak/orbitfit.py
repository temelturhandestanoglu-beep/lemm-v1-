"""Third increments on an affine orbit. Only 96 phase-zero training tiles and generated vectors."""
import sys,hashlib
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
import regiontail as rt
from summary import D,sha,read,write
KEYS=('fixed','rank','turn')
WEIGHTS=(0,.25,1)
SEED=8974322
N=16384

def actions(a,b,regular=True):
    inner=lambda x,y:np.sum(x*y,axis=-1,keepdims=True)
    aa,bb,ab=inner(a,a),inner(b,b),inner(a,b)
    u=aa+3./255.**2+np.maximum(0.,bb-2.*aa)if regular else aa
    return dict(fixed=b,rank=b+(b-a)*(ab/u),turn=b+((2.*ab-aa)*b-bb*a)/u)

def synthetic(n,seed):
    rng=np.random.default_rng(seed)
    def unit(z):return z/np.linalg.norm(z,axis=-1,keepdims=True)
    batches=[]
    while sum(len(x)for x in batches)<n:
        x=rng.uniform(0.,1.,(n,3))
        x[:n//2]*=.24
        r=unit(rng.normal(size=x.shape))
        s=unit(np.cross(r,rng.normal(size=x.shape)))
        length=rng.uniform(1.,32.,(n,1))/255.
        scale=rng.uniform(.7,1.15,(n,1))
        theta=rng.uniform(-np.pi/4.,np.pi/4.,(n,1))
        y=[x]
        for j in range(3):
            y.append(y[-1]+length*(scale**j)*(np.cos(j*theta)*r+np.sin(j*theta)*s))
        v=np.stack(y,axis=1)
        batches.append(v[np.all((v>0.)&(v<1.),axis=(1,2))])
    return tuple(np.concatenate(batches)[:n].transpose(1,0,2))

def base(x,p,q):
    m=rt.a.sf.features(x,p,q)[1][:,rt.IDS].copy()
    z=rt.a.channel(x,p,q)[...,:6].copy()
    return m,z-z.mean(1,keepdims=True)

def add(m,z,c):
    avg=c.mean(1,keepdims=True)
    return np.column_stack([m,avg]),np.concatenate((z,(c-avg)[...,None]),axis=2)

def design(x,p,q,key):
    return add(*base(x,p,q),actions(p-x,q-p)[key])

def output(m,h,w):
    return (m@w[:17])[:,None]+h@w[17:]

def objective(m,h,t):
    g=rt.a.block(m,h,(t,t,np.zeros_like(t),t,t))
    ix=[*range(24),-1]
    g=g[ix][:,ix].copy()
    g[:-1,-1]*=-1
    g[-1,:-1]*=-1
    return g

def solve(H,F,weight,initial):
    # Scale the common-brightness block, keeping the bounded coefficients separate.
    T=np.eye(25)
    T[:16,:16]=np.linalg.inv(np.linalg.cholesky(H[0,:16,:16]).T)
    for j in range(16,24):T[j,j]=1./np.sqrt(max(1.e-10,H[0,j,j]))
    M=T.T@H@T
    R=T.T@(F/F[-1,-1])@T
    def cost(y):
        v=np.r_[y[:-1],1.]
        return y[-1]+weight*v@R@v, np.r_[2.*weight*(R@v)[:-1],1.]
    def con(y):
        v=np.r_[y[:-1],1.]
        return y[-1]-M@v@v
    def jac(y):
        v=np.r_[y[:-1],1.]
        return np.column_stack([-2.*(M@v)[:,:-1],np.ones(len(M))])
    v=np.r_[initial,1.]
    start=np.r_[np.linalg.solve(T,v)[:-1],max(H@v@v)]
    b=[(None,None)]*16+[(0.,1./T[j,j])for j in range(16,24)]+[(None,None)]
    out=minimize(cost,start,method='SLSQP',jac=True,bounds=b,constraints=dict(type='ineq',fun=con,jac=jac),
                 options=dict(maxiter=300,ftol=1.e-10))
    w=np.rint((T[:-1,:-1]@out.x[:-1])*8192.)/8192.
    assert np.all((w[16:]>=0.)&(w[16:]<=1.))
    return w,dict(ok=bool(out.success),steps=int(out.nit),status=int(out.status),loss=float(out.fun))

def assess(rows,w):
    result={s:[]for s in rt.a.STAGES}
    for m,h,(x,p,q,one,three)in rows:
        for stage,y in zip(result,rt.a.stages(q,output(m,h,w)),strict=True):
            result[stage].append(rt.a.stats(y,x,q,one,three).tolist())
    return result

def evaluate(synth,w):
    m,h,q,z=synth
    raw=output(m,h,w)
    results={}
    for k,y in zip(rt.a.STAGES,rt.a.stages(q,raw),strict=True):
        diff=(y-z)*255.
        length=np.sum(diff*diff,axis=1)**.5
        dark=np.max(q,axis=1)<.24
        t=np.linalg.norm(y-q,axis=1)
        i=int(length.argmax())
        results[k]=dict(rms=float(np.mean(diff*diff)**.5),dark=float(np.mean(diff[dark]**2)**.5),
             worst=float(length[i]),index=i,step=float(np.mean(t*t)**.5*255.),
             reversed=int(np.sum(np.sum((y-q)*(z-q),axis=1)<-1.e-14)))
    return results

def inputs():
    return {k:sha(D/k)for k in ('orbitfit.py','test_orbitfit.py','ORBITFIT-PLAN.md','regiontail.py','forkedaxis.py',
          'evidence/regiontail.json','evidence/stylepair.json','evidence/boughfit.json','slopefamily.py',
          'gladefit.py','gladepair.py','sprigfit.py','stylepair.py','lockfit.py','rgbprojection.py','../koruma/pins.json')}

def study(key,refs,old=None):
    syn=synthetic(N,SEED)
    x,p,q,z=syn
    m,h=design(x,p,q,key)
    synth=(m,h,q,z)
    F=objective(m,h,z-q)
    if old is None:
        rows=[]
        for (m0,z0),r in refs:
            x,p,q=r[:3]
            m,h=add(m0,z0,actions(p-x,q-p)[key])
            rows.append((m,h,r))
        grams=np.stack([rt.a.block(m,h,r)for m,h,r in rows])
    else:grams=np.array(old['grams'])
    ref=np.array(read('stylepair')['reference'])
    H,labels=rt.a.sp.setup(grams,ref,'no_loss')
    prior=read('regiontail')['trials']['single/0'][-1]['w']
    init=np.r_[prior[:16],0.,prior[16:],0.]
    trials={}
    for weight in WEIGHTS:
        path=trials[str(weight)]=[]
        w=init.copy()
        adjust=np.zeros(len(H))
        for j in range(4):
            A=H.copy()
            A[:,-1,-1]+=adjust
            w,state=solve(A,F,weight,w)
            if old is None:scores=assess(rows,w)
            else:scores=old['trials'][str(weight)][j]['scores']
            e=rt.a.errors(scores,ref)
            assert e.shape==(7,15)
            v=np.r_[w,1.]
            np.testing.assert_allclose(H@v@v,e[0],rtol=0.,atol=1.e-8)
            calc=evaluate(synth,w)
            np.testing.assert_allclose(calc['raw']['rms']**2,v@F@v,rtol=0.,atol=1.e-8)
            passed=bool(state['ok']and e.max()<0.)
            path.append(dict(w=w.tolist(),state=state,scores=scores,results=calc,miss=int((e>=0.).sum()),
                             passed=passed,maximum=float(e.max())))
            if old is None:print(key,weight,j,passed,path[-1]['miss'],calc['stored']['rms'],flush=True)
            if passed:break
            adjust=rt.penalty(e)
    return dict(grams=grams.tolist(),labels=labels,trials=trials)

def select(data):
    pool={k+'/'+a:r[-1]['results']['stored']['rms']for k,v in data.items()for a,r in v['trials'].items()if r[-1]['passed']}
    return min(pool,key=pool.get)if pool else None

def run(folder):
    refs=[(base(*r[:3]),r)for _,r in rt.a.data(folder)]
    assert len(refs)==3 and all(len(r[0])==32*108**2 for _,r in refs)
    data={k:study(k,refs)for k in KEYS}
    return dict(pins=inputs(),phase=0,tiles=96,seed=SEED,n=N,laws=data,selection=select(data))

def verify(d):
    assert d['pins']==inputs() and (d['phase'],d['tiles'],d['seed'],d['n'])==(0,96,SEED,N)
    assert tuple(d['laws'])==KEYS and d['selection']==select(d['laws'])
    for key,prior in d['laws'].items():
        assert study(key,None,prior)==prior
    return True

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:
        data=run(Path(sys.argv[1]))
        write('orbitfit',data)
        print('selection',data['selection'])
    assert verify(read('orbitfit'))
