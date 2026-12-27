"""Re-fit with the display-cell error of each style included in the feasible region."""
from pathlib import Path
import sys
import numpy as np
import sprigcarry as sc
from sprigcarry import st
from summary import D,read,write,sha

WIDTHS=(16,14,12)
def pins():
    return {**sc.pins(),**{k:sha(D/k)for k in ('sprigjoint.py','test_sprigjoint.py','evidence/sprigcarry.json')}}

def system(before):
    g=st.subsample(np.asarray(before['grams']),st.CASES['signed'])
    return st.setup(g,np.asarray(before['reference']),'no_loss')
def penalty(cost):return cost.max(0)-cost[0]

def constraint(count):
    order=[0,1,15,2,3,4,5,6,7,8,9,10,14,12,11,13]
    return np.array([*sorted(order[:count]),*range(16,22)])

def choose(mats,count,prior):
    ids=constraint(count)
    cols=[*ids,-1]
    a=mats[:,cols][:,:,cols]
    U=np.eye(count+7)
    U[:count,:count]=np.linalg.inv(np.linalg.cholesky(a[0,:count,:count]).T)
    C=U.T@a@U
    x=np.r_[np.linalg.solve(U[:-1,:-1],prior[ids]),1.]
    def value(z):
        v=np.r_[z[:-1],1.]
        return z[-1]-C@v@v
    def slope(z):return np.column_stack((-2.*(C@np.r_[z[:-1],1.])[:,:-1],np.ones(len(C))))
    sol=st.minimize(lambda z:z[-1],x,jac=lambda z:np.eye(1,len(z),len(z)-1)[0],
              method='SLSQP',bounds=[(None,None)]*count+[(0.,1.)]*6+[(None,None)],
              constraints=dict(type='ineq',fun=value,jac=slope),options=dict(ftol=1.e-11,maxiter=500))
    w=np.zeros(22)
    w[ids]=np.rint((U[:-1,:-1]@sol.x[:-1])*8192.)/8192.
    assert st.valid(w,'signed',None)
    return w,dict(success=bool(sol.success),status=int(sol.status),obj=float(sol.fun))

def evaluate(rows,w,kind):
    scores={key:[]for key in sc.STAGES}
    lost=[]
    for m,ref in rows:
        x,p,q,n1,n3=ref
        e,d,y=sc.sc.outputs(m,x,p,q,'signed',w)
        t=sc.carry(q,e,y,kind)
        series=list(sc.stages(q,t-q))
        series[0]=q+d
        np.testing.assert_array_equal(series[5],sc.cell.encode(t)/255.)
        for label,v in zip(sc.STAGES,series,strict=True):scores[label].append(sc.stats(v,x,q,n1,n3).tolist())
        norm=lambda z:np.linalg.norm(sc.cell.opp(z),axis=1)
        mask=(q==n3).all(-1)
        lost.append([int(((norm(a)<norm(q)-1.e-10)&mask).sum())for a in (series[1],series[5])])
    return scores,lost

def run(folder):
    rows=list(sc.sc.gf.data(folder))
    before=read('stylepair')
    bench=read('sprigcarry')
    matrices,labels=system(before)
    trials={}
    for kind,count in [('common',16),('minimum',16),('local',16),('base',14),('base',12)]:
        prior=sc.weight()
        shift=penalty(np.array(bench['limits'][kind]['values']))
        history=trials[kind+'/'+str(count)]=[]
        for step in range(6):
            m=matrices.copy()
            m[:,-1,-1]+=shift
            w,fit=choose(m,count,prior)
            ms,loss=evaluate(rows,w,kind)
            cost=np.array([st.targets(v,before['reference'],'no_loss')for v in ms.values()])
            i,j=np.unravel_index(cost.argmax(),cost.shape)
            history.append(dict(weights=w.tolist(),measures=ms,loss=loss,fit=fit,correction=shift.tolist(),
                     costs=cost.tolist(),passed=bool(cost.max()<0.)))
            print(kind,count,step,history[-1]['passed'],sc.STAGES[i],labels[j],round(float(cost.max()),6),np.sum(loss,0),flush=True)
            if history[-1]['passed']or np.array_equal(prior,w):break
            prior=w
            shift=penalty(cost)
    return dict(pins=pins(),phase=0,tiles=96,trials=trials)
def verify(doc):
    assert doc['pins']==pins()and doc['phase']==0 and doc['tiles']==96
    before=read('stylepair')
    bench=read('sprigcarry')
    matrices,labels=system(before)
    assert len(doc['trials'])==5
    for name,history in doc['trials'].items():
        kind,count=name.split('/')
        prior=sc.weight()
        shift=penalty(np.asarray(bench['limits'][kind]['values']))
        for j,t in enumerate(history):
            m=matrices.copy()
            m[:,-1,-1]+=shift
            np.testing.assert_allclose(t['correction'],shift,atol=1.e-10,rtol=0.)
            w,fit=choose(m,int(count),prior)
            np.testing.assert_array_equal(w,t['weights'])
            cost=np.array([st.targets(v,before['reference'],'no_loss')for v in t['measures'].values()])
            u=np.r_[w,1.]
            np.testing.assert_allclose(matrices@u@u,cost[0],atol=1.e-8,rtol=0.)
            np.testing.assert_allclose(cost,t['costs'],atol=1.e-10,rtol=0.)
            assert t['passed']==bool(cost.max()<0.) and (not t['passed'] or j==len(history)-1)
            prior=w
            shift=penalty(cost)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    doc=run(Path(sys.argv[1]))if len(sys.argv)>1 else read('sprigjoint')
    verify(doc)
    if len(sys.argv)>1:write('sprigjoint',doc)
