"""Fit through the legal range. Full training Gram plus a sampled clipping correction."""
from pathlib import Path
from functools import lru_cache
import json,sys
import numpy as np
import scipy
from scipy.optimize import minimize
import tangentfit as t
from summary import D,read,sha,write
EPS=1.e-9
SEED=751076
SIZE=15552

def pins():
    return {**t.pins(),**{k:sha(D/k)for k in ('tangentsolve.py','test_tangentsolve.py','evidence/tangentfit.json')}}

class Matrix:
    def __init__(self,rows,r):
        self.m=np.vstack([s[0]for s in rows])*255.
        x,q,n1,n3=[np.vstack([s[2][i]for s in rows]) for i in range(4)]
        rg,bg=t.opp(q).T
        u=np.column_stack((-bg,np.zeros(len(q)),rg))
        u-=u.mean(-1,keepdims=True)
        u/=np.maximum(1.e-20,np.linalg.norm(u,axis=1,keepdims=True))
        self.u=u
        self.a=np.column_stack([(u*np.vstack([s[1][j]for s in rows])).sum(-1)for j in range(r)])*255.
        self.goals=np.stack([z-q for z in (n1,x,q,n3)],axis=1)*255.
        self.lo,self.hi=[v*255. for v in t.fit.rgb.bounds(q)]
        high=np.full(len(q),np.inf)
        low=-high
        for i in range(3):
            for j in range(3):
                if i==j:continue
                d=u[:,j]-u[:,i]
                f=(self.hi[:,j]-self.lo[:,i])/np.where(d==0.,1.,d)
                high=np.minimum(high,np.where(d>0.,f,np.inf))
                low=np.maximum(low,np.where(d<0.,f,-np.inf))
        self.low,self.high=low,high
        self.idx=np.arange(len(q))

    def values(self,w):
        # For each pixel all angular predictors have the same axis. Their scalar
        # coordinate clips first, then one common shift clips to the intersection.
        g0=self.m@w[:16]
        v0=self.a@w[16:]
        v=np.clip(v0,self.low,self.high)
        y=self.u*v[:,None]
        lower=self.lo-y
        upper=self.hi-y
        i,j=lower.argmax(1),upper.argmin(1)
        l,h=lower[self.idx,i],upper[self.idx,j]
        glive=(l<g0)&(g0<h)
        vlive=(self.low<v0)&(v0<self.high)
        u0=self.u[self.idx,np.where(g0<=l,i,j)]
        g=np.clip(g0,l,h)
        def eval_part(delta,clip):
            residual=delta[:,None,:]-self.goals
            rms=np.sqrt((residual**2).mean((0,2)))
            scale=1./(3.*len(g)*rms)
            dy=residual.sum(2)
            dv=np.einsum('ijk,ik->ij',residual,self.u)
            if clip:
                dv=(dv-dy*(u0*~glive)[:,None])*vlive[:,None]
                dy=dy*glive[:,None]
            return rms,scale[:,None]*np.hstack((dy.T@self.m,dv.T@self.a))
        a,b=eval_part(self.u*v0[:,None]+g0[:,None],False)
        c,d=eval_part(y+g[:,None],True)
        return np.r_[a,c],np.vstack((b,d))

def objective(sample,block,size):
    ids=list(range(16+size))
    gram=block[np.ix_(ids,ids)]
    directions=np.linalg.inv(np.linalg.cholesky(gram).T)
    target=np.zeros((len(ids),4))
    target[:,[0,1,3]]=block[np.ix_(ids,[-4,-2,-3])]
    energy=np.r_[block[-4,-4],block[-2,-2],0.,block[-3,-3]]
    @lru_cache(maxsize=1)
    def cached(key):
        w=directions@np.asarray(key)
        rms,jac=sample.values(w)
        exact2=w@gram@w-2.*w@target+energy
        exactj=gram@w-target.T
        # Correct the small-sample estimate with exact linear second moments.
        r=np.sqrt(np.r_[exact2,exact2+rms[4:]**2-rms[:4]**2])
        j=np.vstack((exactj,exactj+rms[4:,None]*jac[4:]-rms[:4,None]*jac[:4]))
        return r,(j/r[:,None])@directions
    return directions,lambda vec:cached(tuple(vec))

def complete(rows,w,level):
    scores={k:[]for k in t.fit.STAGES}
    losses={k:[]for k in scores}
    for m,a,(x,q,n1,n3) in rows:
        v=sum(k*z for k,z in zip(w[16:],a))
        norm=np.linalg.norm(t.opp(q),axis=1)
        for k,y in zip(scores,t.stages(q,(m@w[:16])[:,None],v),strict=True):
            scores[k].append(t.stats(y,x,q,n1,n3).tolist())
            losses[k].append(int((255.*(norm-np.linalg.norm(t.opp(y),axis=1))>EPS).sum()))
    slack=t.fit.margin(scores,np.array([[level,14.03,1.94]]))[0]
    return dict(measures=scores,slack=slack.tolist(),passed=bool(slack.min()>=0.),reduced=losses)

def solve(rows,smaller,prior,key,r):
    level=float(key.split('/')[1])
    initial=prior['experiments'][key]['history'][0]
    directions,fn=objective(Matrix(smaller,r),np.asarray(prior['gram']),r)
    vec=np.linalg.solve(directions,initial['solution']['weights'])
    ids=[0,1,2,4,5,6]
    sign=np.array([-1.,1.,1.]*2)
    goals=np.array([level,14.03,1.94]*2)
    extra=np.zeros(6)
    hist=[]
    for k in range(4):
        con=dict(type='ineq',fun=lambda z:sign*(fn(z)[0][ids]-goals)-extra,
                 jac=lambda z:sign[:,None]*fn(z)[1][ids])
        res=minimize(lambda z:fn(z)[0][-1],vec,jac=lambda z:fn(z)[1][-1],method='SLSQP',
                     constraints=[con],options=dict(ftol=1.e-9,maxiter=90))
        vec=res.x
        w=np.rint(8192.*(directions@vec))/8192.
        detail=complete(rows,w,level)
        hist.append(dict(slsqp=bool(res.success),status=str(res.message),iterations=int(res.nit),
                margin=extra.tolist(),prediction=fn(vec)[0].tolist(),weights=w.tolist(),**detail))
        print(key,k,res.success,res.nit,np.round(detail['slack'],6),np.round(np.sqrt(np.mean(
              np.square(detail['measures']['projected']),axis=0)),6),flush=True)
        if detail['passed'] or not res.success:break
        # Separate constraints for the continuous unbounded and bounded operators.
        a=np.array(list(detail['measures'].values()))
        m=np.sqrt(np.mean(a**2,axis=1))[:,:3]
        loss=np.vstack((m[0]-goals[:3],m[1:]-goals[:3]))*sign[:3]
        change=np.r_[loss[0],loss[1:].min(0)]
        extra+=np.where(change<0.,.001-1.15*change,0.)
    return hist

def run(folder):
    source=pins()
    prior=read('tangentfit')
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    rows=[]
    smaller=[]
    rng=np.random.default_rng(SEED)
    for style in t.sg.calibration.STYLES:
        x,p,q,n1,n3=np.stack(t.sg.calibration.read(folder,style,paths))/255.
        assert len(q)==373248
        m,_=t.c.inputs(x,p,q)
        a=list(t.vectors(x,p,q).values())
        refs=(x,q,n1,n3)
        rows.append((m,a,refs))
        ids=np.sort(rng.choice(len(q),SIZE,replace=False))
        smaller.append((m[ids],[y[ids]for y in a],[y[ids]for y in refs]))
    results={}
    for size,key in ((4,'four'),(8,'all')):
        for lvl in t.c.LEVELS:
            name=key+'/'+str(lvl)
            results[name]=solve(rows,smaller,prior,name,size)
    assert source==pins()
    return dict(pins=source,phase=0,tiles=96,seed=SEED,per_style=SIZE,numpy=np.__version__,
                scipy=scipy.__version__,results=results)

def check(doc):
    assert doc['pins']==pins() and doc['seed']==SEED and doc['phase']==0 and doc['tiles']==96 and doc['per_style']==SIZE
    assert set(doc['results'])=={name+'/'+str(v)for v in t.c.LEVELS for name in ('four','all')}
    for name,rows in doc['results'].items():
        assert 0<len(rows)<=4
        for i,row in enumerate(rows):
            level=float(name.split('/')[1])
            assert len(row['weights'])==(20 if name.startswith('four')else 24)
            assert all(v*8192==round(v*8192)for v in row['weights'])
            s=t.fit.margin(row['measures'],np.array([[level,14.03,1.94]]))[0]
            assert row['slack']==s.tolist() and row['passed']==bool(s.min()>=0.)
            assert not any(row['reduced'][k][j]for k in ('raw','projected')for j in range(3))
            if row['passed'] or not row['slsqp']:assert i==len(rows)-1

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        check(doc)
        write('tangentsolve',doc)
    else:check(read('tangentsolve'))
