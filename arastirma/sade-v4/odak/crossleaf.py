"""Learn an off-diagonal colour response to Q. No access to adjacent pixels."""
from pathlib import Path
import sys,numpy as np
from summary import D,read,sha,write
import slopefamily
from sprigcarry import st,sc,stats,stages,STAGES
from sprigjoint import penalty

TRIALS=('b/linear','b/linear/free','b/many','s/many','t/many','b/many/free','s/many/free','t/many/free')
def brightness(x,p):
    return slopefamily.features(x,p,p)[1][:,:40].copy()

def size(key):
    assert key in TRIALS
    return (6 if key.endswith('/free')else 3),(1 if 'linear' in key else 5)

def channels(x,p,q,key):
    count,n=size(key)
    b=q-p
    h={'b':b,'s':q-x,'t':b-(p-x)}[key[0]]
    terms=[h]
    if n==5:
        terms.extend([h/(1.+8.*x),h/(1.+16.*abs(h)),h*abs(h)/(1./32.+x+abs(h)),h*x])
    v=np.stack(terms,-1)
    parts=[sc.s.features(x,p,'signed')]
    if count==3:
        z=v[:,None]*(1.-np.eye(3))[None,:,:,None]
        parts.append(z.reshape(len(x),3,-1))
    else:
        for i in range(3):
            for j in range(3):
                if j!=i:parts.append(v[:,None,j,:]*np.eye(3)[None,:,i:i+1])
    return np.concatenate(parts,axis=-1)

def block(m,z,r):
    x,p,q,n1,n3=r
    a=np.concatenate([z,np.stack((n1-q,n3-q,x-q,p-q),axis=-1)],axis=-1)
    d=m.T@a.mean(1)
    b=a.reshape(-1,a.shape[-1])
    return np.block([[m.T@m,d],[d.T,b.T@b/3.]])*(255.**2/len(q))

def raw(m,z,w):
    return (m@w[:40])[:,None]+z@w[40:]

def valid(w,key):
    k,n=size(key)
    return (len(w)==46+k*n and np.isfinite(w).all() and
        np.array_equal(w*8192.,np.rint(w*8192.)) and min(w[40:])>=0. and max(w[40:46])<=1.
        and max(w[46:].reshape(k,n).sum(1))<=1.)

def train(M,key,start):
    k,n=size(key)
    U=np.eye(len(M[0]))
    U[:40,:40]=np.linalg.inv(np.linalg.cholesky(M[0,:40,:40]).T)
    C=U.T@M@U
    x=np.r_[np.linalg.solve(U[:-1,:-1],start),1.]
    T=np.zeros((k,len(x)))
    T[:,46:-1]=np.repeat(np.eye(k),n,axis=1)
    def val(z):
        v=np.r_[z[:-1],1.]
        return np.r_[z[-1]-C@v@v,1.-T@z]
    def der(z):
        return np.vstack([np.column_stack((-2.*(C@np.r_[z[:-1],1.])[:,:-1],np.ones(len(M)))),-T])
    sol=st.minimize(lambda z:z[-1],x,jac=lambda z:np.eye(1,len(z),len(z)-1)[0],method='SLSQP',
            bounds=[(None,None)]*40+[(0.,1.)]*(len(x)-41)+[(None,None)],
            constraints=dict(type='ineq',fun=val,jac=der),options=dict(ftol=1.e-10,maxiter=800))
    w=U[:-1,:-1]@sol.x[:-1]
    q=np.rint(w*8192.)
    for row in q[46:].reshape(k,n):
        row[row.argmax()]-=max(0.,row.sum()-8192.)
    w=q/8192.
    assert valid(w,key)
    return w,dict(success=bool(sol.success),value=float(sol.x[-1]),status=int(sol.status))

def measure(rows,w):
    scores={name:[]for name in STAGES}
    for m,z,r in rows:
        x,p,q,n1,n3=r
        for name,y in zip(STAGES,stages(q,raw(m,z,w)),strict=True):
            scores[name].append(stats(y,x,q,n1,n3).tolist())
    return scores

def pins():
    return dict(slopefamily.inputs(),**{k:sha(D/k)for k in ('crossleaf.py','test_crossleaf.py','evidence/slopefamily.json',
                  'sprigjoint.py','lockfit.py','lockops.py','rgbprojection.py')})

def run(folder):
    ref=read('stylepair')['reference']
    out={}
    base=[(brightness(*r[:2]),r)for _,r in sc.gf.data(folder)]
    for key in TRIALS:
        rows=[(m,channels(*r[:3],key),r)for m,r in base]
        grams=np.stack([block(*row)for row in rows])
        M,labels=st.setup(grams,np.asarray(ref),'no_loss')
        prior=np.zeros(M.shape[1]-1)
        shift=np.zeros(len(M))
        history=[]
        for step in range(5):
            H=M.copy()
            H[:,-1,-1]+=shift
            w,sol=train(H,key,prior)
            scores=measure(rows,w)
            costs=np.array([st.targets(v,ref,'no_loss')for v in scores.values()])
            i,j=np.unravel_index(costs.argmax(),costs.shape)
            history.append(dict(weights=w.tolist(),solve=sol,scores=scores,shift=shift.tolist(),passed=bool(costs.max()<0.),
                                worst=float(costs.max()),at=[STAGES[i],labels[j]],miss=int((costs>=0.).sum())))
            print(key,step,sol['success'],round(sol['value'],6),round(float(costs.max()),6),STAGES[i],labels[j],history[-1]['miss'],flush=True)
            if history[-1]['passed']or np.array_equal(prior,w) or costs[0].max()>=0. and step==0:break
            prior=w
            shift=penalty(costs)
        out[key]=dict(grams=grams.tolist(),history=history)
        del rows
    return dict(pins=pins(),tiles=96,phase=0,trials=out)

def verify(d):
    assert d['pins']==pins() and d['tiles']==96 and d['phase']==0 and tuple(d['trials'])==TRIALS
    ref=read('stylepair')['reference']
    old=np.array(read('slopefamily')['grams'])[:,list(range(40))+list(range(130,140))][:,:,list(range(40))+list(range(130,140))]
    for key,t in d['trials'].items():
        grams=np.array(t['grams'])
        sel=list(range(46))+[-4,-3,-2,-1]
        np.testing.assert_allclose(grams[:,sel][:,:,sel],old,atol=1.e-9,rtol=0.)
        M,labels=st.setup(grams,np.asarray(ref),'no_loss')
        prior=np.zeros(M.shape[1]-1)
        shift=np.zeros(len(M))
        assert 1<=len(t['history'])<=5
        for step,r in enumerate(t['history']):
            np.testing.assert_allclose(r['shift'],shift,rtol=0.,atol=1.e-10)
            H=M.copy()
            H[:,-1,-1]+=shift
            w,sol=train(H,key,prior)
            np.testing.assert_array_equal(w,r['weights'])
            assert sol['success']==r['solve']['success']and sol['status']==r['solve']['status']and abs(sol['value']-r['solve']['value'])<1.e-9
            assert tuple(r['scores'])==STAGES
            cost=np.array([st.targets(v,ref,'no_loss')for v in r['scores'].values()])
            np.testing.assert_allclose(M@np.r_[w,1.]@np.r_[w,1.],cost[0],atol=1.e-8,rtol=0.)
            i,j=np.unravel_index(cost.argmax(),cost.shape)
            assert r['at']==[STAGES[i],labels[j]] and r['passed']==bool(cost.max()<0.) and r['miss']==int((cost>=0.).sum())
            assert abs(r['worst']-cost.max())<1.e-10
            done=r['passed']or np.array_equal(prior,w)or cost[0].max()>=0. and step==0 or step==4
            assert bool(done)==(step+1==len(t['history']))
            prior=w
            shift=penalty(cost)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    d=run(Path(sys.argv[1])) if len(sys.argv)>1 else read('crossleaf')
    verify(d)
    if len(sys.argv)>1:write('crossleaf',d)
