"""Crossleaf training with X/P headroom and an integer local search on the same grid."""
from pathlib import Path
import sys,numpy as np
import crossleaf as c
from summary import D,read,write,sha
from pigment import colour
from sprigcarry import st,sc,stats,stages,STAGES

KEYS=tuple(m+'/'+u for m in ('base','x','splitx')for u in ('b','t'))
def design(x,p):
    a=p-x
    def room(z):
        cap=np.minimum(z,1.-z).min(1,keepdims=True)
        return cap/(cap+6./255.)
    r,u=room(p),room(x)
    centre=x-x.mean(1,keepdims=True)
    v=abs(a)
    h=1./(1.+8.*x)
    total=a.sum(1,keepdims=True)
    # The third centred term is the negative sum of the first two.
    return np.column_stack([c.brightness(x,p),r*a,u*a,a/(1.+8.*p),
           (total*(h-h.mean(1,keepdims=True)))[:,:2],u*v,r*v,a*centre/(.125+abs(centre)),
           a*total/(.125+abs(total)),h*v,a*a.mean(1,keepdims=True)])

def chroma(x,p,q,key):
    name,h=key.split('/')
    return np.concatenate([colour(x,p,name),c.channels(x,p,q,h+'/many/free')[:,:,6:]],axis=2)

def legal(w):
    return (len(w) in (105,111,135) and np.isfinite(w).all()and min(w[69:])>=0. and max(w[69:])<=1.
       and max(w[-30:].reshape(6,5).sum(1))<=1. and np.array_equal(w*8192.,np.rint(w*8192.)))

def snap(w):
    q=np.rint(8192.*w)
    for v in q[-30:].reshape(6,5):
        v[v.argmax()]-=max(0.,v.sum()-8192.)
    y=q/8192.
    assert legal(y)
    return y

def maximum(M,w):
    u=np.r_[w,1.]
    return float((M@u@u).max())

def repair(M,w):
    # Use the exact quadratic move, then verify the chosen point independently.
    assert legal(w)
    eye=np.eye(len(w))/8192.
    steps=np.vstack((eye,-eye))
    diag=np.diagonal(M,axis1=1,axis2=2)[:,:-1]/8192.**2
    base=maximum(M,w)
    for it in range(48):
        u=np.r_[w,1.]
        g=M@u
        h=2.*g[:,:-1]/8192.
        score=((g@u)[:,None]+np.column_stack((diag+h,diag-h))).max(0)
        choices=w+steps
        ok=(choices[:,69:].min(1)>=0.)&(choices[:,69:].max(1)<=1.)&(choices[:,-30:].reshape(-1,6,5).sum(2).max(1)<=1.)
        best=np.where(ok,score,np.inf).argmin()
        if not ok[best]or score[best]>=maximum(M,w)-1.e-10:break
        w=choices[best]
    else:it=48
    assert legal(w)and maximum(M,w)<=base+1.e-10
    return w,it

def solve(M,start):
    U=np.eye(len(M[0]))
    U[:69,:69]=np.linalg.inv(np.linalg.cholesky(M[0,:69,:69]).T)
    C=U.T@M@U
    x=np.r_[np.linalg.solve(U[:-1,:-1],start),1.]
    T=np.zeros((6,len(x)))
    T[:,-31:-1]=np.repeat(np.eye(6),5,axis=1)
    def val(z):
        v=np.r_[z[:-1],1.]
        return np.r_[z[-1]-C@v@v,1.-T@z]
    def der(z):
        return np.vstack((np.column_stack((-2.*(C@np.r_[z[:-1],1.])[:,:-1],np.ones(len(M)))),-T))
    sol=st.minimize(lambda z:z[-1],x,jac=lambda z:np.eye(1,len(z),len(z)-1)[0],method='SLSQP',
                   bounds=[(None,None)]*69+[(0.,1.)]*(len(x)-70)+[(None,None)],
                   constraints=dict(type='ineq',fun=val,jac=der),options=dict(ftol=1.e-10,maxiter=400))
    return snap(U[:-1,:-1]@sol.x[:-1]),dict(success=bool(sol.success),status=int(sol.status),value=float(sol.x[-1]))

def pins():
    return {k:sha(D/k)for k in ('crossroom.py','test_crossroom.py','crossleaf.py','pigment.py',
            'evidence/pigment.json','evidence/crossleaf.json','stylepair.py','evidence/stylepair.json',
            'lockfit.py','rgbprojection.py','sprigjoint.py','slopefamily.py','calibration.py','../koruma/pins.json')}

def scores(rows,w):
    d={k:[]for k in STAGES}
    for m,z,r in rows:
        x,p,q,n1,n3=r
        delta=(m@w[:69])[:,None]+z@w[69:]
        for k,y in zip(STAGES,stages(q,delta),strict=True):
            d[k].append(stats(y,x,q,n1,n3).tolist())
    return d

def trial(key,rows=None,record=None):
    assert key in KEYS
    before=read('stylepair')
    ref=before['reference']
    g=np.array(record['grams']) if rows is None else np.stack([c.block(*row)for row in rows])
    ix=[*range(40),*range(69,len(g[0])-34),*range(len(g[0])-4,len(g[0]))]
    assert g.shape==(3,len(g[0]),len(g[0]))
    assert len(ix)==44+{'base':6,'x':12,'splitx':36}[key.split('/')[0]]
    old=read('pigment')['experiments'][key.split('/')[0]]['grams']
    np.testing.assert_allclose(g[:,ix][:,:,ix],old,atol=1.e-9,rtol=0.)
    M,labels=st.setup(g,np.array(ref),'no_loss')
    hist=[]
    prior=np.zeros(M.shape[1]-1)
    shift=np.zeros(len(M))
    for i in range(6):
        H=M.copy()
        H[:,-1,-1]+=shift
        v,sol=solve(H,prior)
        w,steps=repair(H,v) if i else (v,0)
        ms=scores(rows,w) if rows is not None else record['history'][i]['scores']
        assert tuple(ms)==STAGES
        cost=np.array([st.targets(u,ref,'no_loss')for u in ms.values()])
        z=np.r_[w,1.]
        np.testing.assert_allclose(M@z@z,cost[0],atol=1.e-8,rtol=0.)
        a,b=np.unravel_index(cost.argmax(),cost.shape)
        hist.append(dict(solve=sol,weights=w.tolist(),before=maximum(H,v),after=maximum(H,w),steps=steps,
                         scores=ms,shift=shift.tolist(),passed=bool(cost.max()<0.),worst=float(cost.max()),
                         stage=STAGES[a],label=labels[b],miss=int((cost>=0.).sum())))
        if rows is not None:print(key,i,sol['success'],steps,round(float(cost.max()),7),STAGES[a],labels[b],hist[-1]['miss'],flush=True)
        if cost.max()<0. or np.array_equal(prior,w):break
        prior=w
        shift=c.penalty(cost)
    return dict(grams=g.tolist(),history=hist)

def generate(folder,mode):
    base=[(design(*r[:2]),r)for _,r in sc.gf.data(folder)]
    out={}
    for key in KEYS:
        if key.split('/')[0]!=mode:continue
        out[key]=trial(key,rows=[(m,chroma(*r[:3],key),r)for m,r in base])
    assert len(out)==2
    return dict(pins=pins(),trials=out)

def verify(d):
    assert d['pins']==pins() and tuple(d['trials'])==KEYS and d['phase']==0 and d['tiles']==96
    for key,row in d['trials'].items():
        assert trial(key,record=row)==row

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==4:
        import json
        doc=generate(Path(sys.argv[1]),sys.argv[2])
        Path(sys.argv[3]).write_text(json.dumps(doc,allow_nan=False))
    elif len(sys.argv)==3 and sys.argv[1]=='--join':
        import json
        d=dict(pins=pins(),trials={},phase=0,tiles=96)
        for k in ('base','x','splitx'):
            part=json.loads((Path(sys.argv[2])/(k+'.json')).read_text())
            assert part['pins']==d['pins']
            d['trials'].update(part['trials'])
        verify(d)
        write('crossroom',d)
    else:verify(read('crossroom'))
