"""Quadratic reference losses with independent edit-energy floors. No comparator input."""
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
import json,hashlib
D=Path(__file__).resolve().parent
def solve(m,n,edge,col):
    def form(k,ref):
        v=np.zeros(16)
        if ref is not None:v[ref]=-1.
        a=m[k,:n,:n];b=m[k,:n]@v;c=v@m[k]@v
        return lambda w:w@a@w+2*b@w+c,lambda w:2*(a@w+b)
    # N1 upper error, minimum total response from x, minimum third increment from q.
    objectives=[(*form(i,13),gain)for i,gain in enumerate([1.,col,edge])]
    f=lambda z:sum(k*g(z) for g,j,k in objectives)+.005*(z@z)
    jac=lambda z:sum(k*j(z) for g,j,k in objectives)+.01*z
    constraints=[]
    for ref,sgn,level in [(12,-1.,7.46),(14,1.,14.03),(None,1.,1.94)]:
        r,j=form(0,ref)
        constraints.append(dict(type='ineq',fun=lambda w,r=r,l=level,s=sgn:s*(r(w)-l*l),jac=lambda w,j=j,s=sgn:s*j(w)))
    opts=dict(method='SLSQP',jac=lambda w:jac(w)/100.,constraints=constraints,options=dict(ftol=1.e-10,maxiter=400))
    seeds=[np.eye(n)[0]*.16,np.r_[.14,0.,-.20,.07,.18,-.05,.3,.15,np.zeros(n-8)]]
    seeds+=[np.r_[a,np.zeros(n-8)] for a in [[-.021,.133,-.303,.069,.219,-.168,.495,.312],[0.,.08,-.23,.08,.18,.04,.4,.18]]]
    trials=[minimize(lambda w:f(w)/100.,seed,**opts) for seed in seeds]
    print('attempts',[(x.status,round(float(min(c['fun'](x.x)for c in constraints)),11))for x in trials])
    best=min((x for x in trials if x.success and min(c['fun'](x.x)for c in constraints)>-1.e-8),key=lambda x:x.fun)
    # Retain a quantized feasible point rather than relaxing any bound after rounding.
    r=np.random.default_rng(38281+n)
    v=np.rint(2048.*best.x)+r.integers(-2,3,size=(8192,n))
    v[0]=np.rint(2048.*best.x)
    v=v/2048.
    def bat(k,ref):
        x=np.zeros((len(v),16));x[:,:n]=v
        if ref is not None:x[:,ref]=-1.
        return np.sum((x@m[k])*x,axis=1)
    objective=bat(0,13)+col*bat(1,13)+edge*bat(2,13)+.005*(v*v).sum(1)
    mask=(bat(0,12)<=7.46**2)&(bat(0,14)>=14.03**2)&(bat(0,None)>=1.94**2)
    assert mask.any()
    at=np.argmin(np.where(mask,objective,np.inf))
    return np.r_[v[at],np.zeros(12-n)].tolist(),[float(np.sqrt(bat(0,i)[at]))for i in (12,13,14,None)]
if __name__=='__main__':
    if not __debug__:raise RuntimeError('No optimized Python')
    src=D/'evidence/jointmoments.json'
    m=np.array(json.loads(src.read_text())['matrix'])
    weights={}
    for name,n,edge,col in [('plane',8,.10,.5),('facet',12,.25,.5),('rivet',12,1.,.5),('relief',12,2.,1.)]:
        w,s=solve(m,n,edge,col)
        weights[name]=dict(weights=w,n=n,edge=edge,col=col,rms=s)
        print(name,np.round(s,5),np.round(w,3))
    sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    (D/'evidence/jointweights.json').write_text(json.dumps(dict(weights=weights,
        inputs={str(p.relative_to(D)):sha(p)for p in [src,Path(__file__).resolve()]}),indent=1)+'\n')
