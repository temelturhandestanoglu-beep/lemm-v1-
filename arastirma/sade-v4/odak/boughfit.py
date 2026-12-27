"""Training-only greedy selection of a short common shift for signed channel corrections."""
from pathlib import Path
import sys
import slopefamily as sf
import sprigcarry as sc
import numpy as np
from summary import *
import stylepair as st
from sprigjoint import penalty
f=read('slopefamily');g=np.array(f['grams'])
terms=f['terms']
ref=read('stylepair')['reference']
M,labels=st.setup(g,np.array(ref),'no_loss')
def choose(cols,A):
 a=A[:,cols][:,:,cols]
 n=len(cols)-7
 U=np.eye(n+7)
 U[:n,:n]=np.linalg.inv(np.linalg.cholesky(a[0,:n,:n]).T)
 C=U.T@a@U
 x=np.r_[np.zeros(n+6),1.]
 def value(z):
  v=np.r_[z[:-1],1.]
  return z[-1]-C@v@v
 def slope(z):return np.column_stack((-2.*(C@np.r_[z[:-1],1.])[:,:-1],np.ones(len(C))))
 sol=st.minimize(lambda z:z[-1],x,jac=lambda z:np.eye(1,len(z),len(z)-1)[0],
              method='SLSQP',bounds=[(None,None)]*n+[(0.,1.)]*6+[(None,None)],
              constraints=dict(type='ineq',fun=value,jac=slope),options=dict(ftol=1.e-10,maxiter=300))
 w=U[:-1,:-1]@sol.x[:-1]
 return sol,w
COST=(0.,1.)
WIDTHS=(10,12,14,16)
def order(H,price):
    cost=np.array([1.+price*({'plain':0,'soft':2,'sat':2,'root':4,'dark':2,'angle':2,'curve':3,'clip':1}.get(t.split('/')[1],1))for t in terms])
    cols=list(range(130,137))
    for i in range(max(WIDTHS)):
        sol,w=choose(cols,H)
        mu=sol.multipliers
        T=np.einsum('i,ijk->jk',mu,H)
        mat=T[:,cols]
        inv=np.linalg.inv(mat[cols[:-1],:-1])
        d=(T.diagonal()-np.einsum('ij,ij->i',mat[:,:-1]@inv,mat[:,:-1]))[:130]
        v=mat[:130]@np.r_[w,1.]
        score=np.where(d>1.e-8,v*v/np.maximum(d,1.e-8)/cost,-1.)
        k=int(score.argmax())
        method='residual'
        if score[k]<=0.:
            # At one feature all candidate curvatures were nonpositive. Re-solve
            # after augmentation, preserving the first exploratory path separately.
            assert not (d>1.e-8).any() and i==1
            tests=[0] if H is M else [j for j in range(130)if j not in cols]
            method='exploratory' if len(tests)==1 else 'exhaustive'
            for j in tests:
                sub,_=choose(cols[:i]+[j]+cols[i:],H)
                if sub.success:score[j]=(sol.x[-1]-sub.x[-1])/cost[j]
            k=int(score.argmax())
        if score[k]<=0.:raise ValueError((i,score[k]))
        cols.insert(i,k)
        yield dict(active=cols[:-7],index=k,method=method,drop=float(score[k]),name=terms[k],success=bool(sol.success))

def synth():
    rng=np.random.default_rng(362703)
    x=rng.uniform(.01,.99,(4096,3))
    a=rng.uniform(-1.,1.,x.shape)*rng.uniform(.005,.4,(len(x),1))
    p=np.clip(x+a,.01,.99)
    q=np.clip(p+a*rng.normal(0.,1.,a.shape),0.,1.)
    f=lambda p: sf.features(x,p,q)[1]
    base=f(p)
    d=np.vstack([255.*(f(p+h/255.)-base)for h in np.eye(3)])
    return d.T@d/len(d)

def peak(H,w):
    v=np.r_[w,1.]
    return float((H@v@v).max())

def valid(w):
    return np.isfinite(w).all() and min(w[-6:])>=0 and max(w[-6:])<=1 and np.array_equal(w*8192.,np.rint(w*8192.))

def local(H,w):
    assert valid(w)
    eye=np.eye(len(w))/8192.
    directions=np.vstack((eye,-eye))
    diag=np.diagonal(H,axis1=1,axis2=2)[:,:-1]/8192.**2
    for it in range(32):
        v=np.r_[w,1.]
        G=H@v
        h=2.*G[:,:-1]/8192.
        score=((G@v)[:,None]+np.column_stack((diag+h,diag-h))).max(0)
        options=w+directions
        ok=(options[:,-6:].min(1)>=0.)&(options[:,-6:].max(1)<=1.)
        j=int(np.where(ok,score,np.inf).argmin())
        if score[j]>=peak(H,w)-1.e-10:break
        w=options[j]
    else:it=32
    assert valid(w)
    return w,it
def evalone(bases,w,c):
 scores={k:[]for k in sc.STAGES}
 for m,e,r in bases:
  x,p,q,n1,n3=r
  z=(m[:,c[:-7]]@w[:-6])[:,None]+e@w[-6:]
  for name,y in zip(sc.STAGES,sc.stages(q,z),strict=True):
   scores[name].append(sc.stats(y,x,q,n1,n3).tolist())
 a=np.array([st.targets(v,ref,'no_loss')for v in scores.values()])
 return a,scores
def pins():
    return {**sf.inputs(),**{k:sha(D/k)for k in ('boughfit.py','test_boughfit.py','evidence/slopefamily.json',
             'evidence/stylepair.json','sprigjoint.py','lockfit.py','rgbprojection.py','lockops.py','sprigcarry.py')}}

def fit(bases=None,record=None):
    R=synth()
    paths={}
    trials={}
    for mode in ('unpriced','cheap','slope'):
        H=M.copy() if mode=='slope' else M
        if mode=='slope':H[:,:130,:130]+=.8*R
        seq=paths[mode]=list(order(H,1. if mode=='cheap'else 0.))
        for width in WIDTHS:
            tag=mode+'/'+str(width)
            ids=seq[width-1]['active']
            c=ids+list(range(130,137))
            history=trials[tag]=[]
            adjust=np.zeros(len(M))
            for step in range(4):
                B=H.copy()
                B[:,-1,-1]+=adjust
                sol,w=choose(c,B)
                v=np.rint(w*8192.)/8192.
                w,it=local(B[:,c][:,:,c],v)if mode=='slope'else(v,0)
                assert valid(w)
                if record is not None:
                    ms=record['trials'][tag][step]['scores']
                    assert tuple(ms)==sc.STAGES
                    a=np.array([st.targets(y,ref,'no_loss')for y in ms.values()])
                else:a,ms=evalone(bases,w,c)
                u=np.r_[w,1.]
                np.testing.assert_allclose(M[:,c][:,:,c]@u@u,a[0],atol=1.e-8,rtol=0.)
                i,j=np.unravel_index(a.argmax(),a.shape)
                slope=float(np.sqrt(w[:-6]@R[ids][:,ids]@w[:-6]))
                t=dict(weights=w.tolist(),adjust=adjust.tolist(),success=bool(sol.success),objective=float(sol.x[-1]),
                       moves=it,scores=ms,failed=int((a>=0.).sum()),worst=float(a.max()),at=[sc.STAGES[i],labels[j]],
                       slope=slope,passed=bool(a.max()<0. and sol.success))
                history.append(t)
                if bases is not None:print(tag,step,t['worst'],t['at'],t['slope'],flush=True)
                if t['passed']:break
                adjust=penalty(a)
    return dict(pins=pins(),phase=0,tiles=96,paths=paths,trials=trials)

def run(folder):
    bases=[(sf.features(*r[:3])[1],sc.sc.s.features(*r[:2],'signed'),r)for _,r in sc.sc.gf.data(folder)]
    return fit(bases=bases)

def verify(d):assert fit(record=d)==d

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    d=run(Path(sys.argv[1])) if len(sys.argv)>1 else read('boughfit')
    verify(d)
    if len(sys.argv)>1:write('boughfit',d)
