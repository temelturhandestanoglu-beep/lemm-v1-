"""Use a single coefficient vector for all three styles. Verify primal/dual certificates."""
import sys
import numpy as np
from scipy.optimize import minimize,least_squares

import stylebound as sb
from summary import D,read,write,sha

SIGNS=np.array([1.,-1.,-1.])


def forms(blocks,ids,levels):
    # Matrix M represents [w;1]^T M [w;1] for a squared RMS error or constraint.
    n=len(ids)
    def error(b,col):
        c=np.zeros((48,n+1))
        c[ids,np.arange(n)]=1.
        if col is not None:c[col,-1]=-1.
        return c.T@b@c
    constraints=[]
    for b,levels_k in zip(blocks,levels,strict=True):
        for target,sign,limit in zip((44,46,None),SIGNS,levels_k,strict=True):
            m=error(b,target)
            m[-1,-1]-=limit**2
            constraints.append(sign*m)
    objective=error(blocks.mean(0),45)
    return np.stack([objective,*constraints])


def eval_dual(mats,lam):
    m=np.einsum('i,ijk->jk',np.r_[1.,lam],mats)
    g=m[:-1,:-1]
    factor=np.linalg.cholesky(g)
    w=-np.linalg.solve(g,m[:-1,-1])
    v=np.r_[w,1.]
    deriv=mats@v
    values=deriv@v
    linear=deriv[1:,:-1]
    a=np.linalg.solve(factor,linear.T)
    return float(v@m@v),values[1:],-2.*a.T@a,w


def optimize(mats,start):
    # Whiten with the mean feature Gram matrix so curvature checks have comparable scale.
    n=len(mats[0])-1
    change=np.eye(n+1)
    change[:n,:n]=np.linalg.inv(np.linalg.cholesky(mats[0,:n,:n]).T)
    norm=change.T@mats@change
    def f(z):
        try:
            val,grad,_,_=eval_dual(norm,z)
            return -val,-grad
        except np.linalg.LinAlgError:
            # The dual is unbounded below outside its positive definite domain.
            m=norm[0,:n,:n]+np.einsum('i,ijk->jk',z,norm[1:,:n,:n])
            eig,q=np.linalg.eigh(m)
            return 1.e6*(1.-eig[0]),-1.e6*((norm[1:,:n,:n]@q[:,0])@q[:,0])
    fit=minimize(f,start,jac=True,bounds=[(0.,None)]*9,method='SLSQP',
                 options={'ftol':1.e-12,'maxiter':500})
    z=fit.x
    try:
        _,grad,_,_=eval_dual(norm,z)
    except np.linalg.LinAlgError:
        z=start
    keep=np.flatnonzero(z>1.e-7)
    if len(keep):
        def reduced(v):
            full=np.zeros(9)
            full[keep]=v
            _,gr,h,_=eval_dual(norm,full)
            return gr[keep],h[np.ix_(keep,keep)]
        try:
            res=least_squares(lambda v:reduced(v)[0],z[keep],jac=lambda v:reduced(v)[1],
                              bounds=(0,np.inf),xtol=1.e-14,ftol=1.e-14,gtol=1.e-14,max_nfev=120)
            alt=z*0.
            alt[keep]=res.x
            if f(alt)[0]<=f(z)[0]+1.e-11:z=alt
        except np.linalg.LinAlgError:
            pass
    lower,grad,_,w=eval_dual(mats,z)
    eig=np.linalg.eigvalsh(np.einsum('i,ijk->jk',np.r_[1.,z],norm)[:-1,:-1])
    v=np.r_[w,1.]
    values=(mats@v)@v
    np.testing.assert_allclose(values[1:],grad,rtol=0.,atol=1.e-9)
    certified=bool(eig.min()>0 and grad.max()<=1.e-8 and abs(values[0]-lower)<1.e-8)
    return dict(certified=certified,status=fit.message,iterations=fit.nit,lower_squared=lower,
                rms=float(np.sqrt(values[0])),gap=float(values[0]-lower),violation=float(max(0.,grad.max())),
                min_eigenvalue=float(eig.min()),multipliers=z.tolist(),weights=w.tolist())


def inputs():
    return {k:sha(D/k)for k in ('stylejoint.py','stylebound.py','evidence/stylebound.json')}


def run(source):
    blocks=np.array(source['blocks'])
    result={}
    for k,ids in sb.BASES.items():
        sub=result[k]={}
        start=np.tile(source['results'][k]['pooled']['multipliers'],3)/3.
        for mode,levels in sb.budgets(blocks).items():
            mats=forms(blocks,ids,levels)
            record=optimize(mats,start)
            w=np.zeros(44)
            w[ids]=record['weights']
            record['styles']={tag:sb.measures(b,w).tolist()for tag,b in zip(sb.STYLES,blocks)}
            sub[mode]=record
    # Normalise the failed dual direction, round to integers, and check it separately.
    weights=[325,155,21,300,176,0,23,0,0]
    return dict(inputs=inputs(),results=result,
                infeasible=dict(space='total',mode='equal',per_mille=weights,minimum_exceeds=.09))


def verify(doc,source):
    sb.verify(source)
    assert doc['inputs']==inputs()
    assert set(doc['results'])==set(sb.BASES)
    cert=doc['infeasible']
    assert cert['space']=='total' and cert['mode']=='equal' and cert['minimum_exceeds']==.09
    z=np.array(cert['per_mille'])/1000.
    assert len(z)==9 and np.all(z>=0) and abs(z.sum()-1.)<1.e-12
    a=forms(np.array(source['blocks']),sb.BASES['total'],np.tile(sb.GOAL,(3,1)))
    weighted=np.einsum('i,ijk->jk',z,a[1:])
    weighted[-1,-1]-=cert['minimum_exceeds']
    np.linalg.cholesky(weighted)
    blocks=np.array(source['blocks'])
    for k,ids in sb.BASES.items():
        for mode,levels in sb.budgets(blocks).items():
            row=doc['results'][k][mode]
            mats=forms(blocks,ids,levels)
            z=np.array(row['multipliers'])
            assert np.all(z>=0.)
            value,g,_,w=eval_dual(mats,z)
            np.testing.assert_allclose(w,row['weights'],rtol=0.,atol=1.e-8)
            assert abs(value-row['lower_squared'])<1.e-8
            ww=np.zeros(44)
            ww[ids]=row['weights']
            r=np.array([sb.measures(b,ww) for b in blocks])
            np.testing.assert_allclose(r,list(row['styles'].values()),rtol=0.,atol=1.e-9)
            np.testing.assert_allclose(((r[:,:3]**2-levels**2)*SIGNS).ravel(),g,rtol=0.,atol=1.e-8)
            primal=np.mean(r[:,3]**2)
            assert abs(primal-row['rms']**2)<1.e-8 and abs(primal-value-row['gap'])<1.e-8
            assert abs(row['violation']-max(0.,g.max()))<1.e-8
            assert row['certified']==bool(g.max()<=1.e-8 and abs(primal-value)<1.e-8)
            print(k,mode,row['certified'],row['status'],row['rms'],row['gap'],row['violation'])


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    source=read('stylebound')
    if '--rerun' in sys.argv:
        out=run(source)
        verify(out,source)
        write('stylejoint',out)
    else:verify(read('stylejoint'),source)
