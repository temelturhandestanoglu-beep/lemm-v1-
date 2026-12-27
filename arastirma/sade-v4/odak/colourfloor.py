"""Necessary conditions on one input colour and on a shared response to Q. Training only."""
from pathlib import Path
import json,sys
import numpy as np
from summary import D,read,write,sha
import calibration as c
import frontier

LEVELS=(7.46,7.38)
RESPONSE=(0.,.25,.5,.75,1.,1.25,1.5,'best','oracle')
# Columns are N3-X, N1-X, X-X, Q-X. Code units with equal weight per RGB channel.
def pins():
    return {**c.sources(),**{k:sha(D/k)for k in ('colourfloor.py','frontier.py','evidence/stylebound.json')}}

def split(x,y):
    if x.shape!=(len(y),3) or not ((x>=0)&(x<=255)&(x==np.floor(x))).all():raise ValueError('RGB8')
    labels=x.astype(np.int64)@np.array([65536,256,1])
    keys,inv,counts=np.unique(labels,return_inverse=True,return_counts=True)
    avg=y.mean(1,keepdims=True)
    chroma=y-avg
    group=np.zeros((len(keys),3,4))
    for i in range(3):
        for j in range(4):
            group[:,i,j]=np.bincount(inv,weights=chroma[:,i,j])/counts
    # This is the residual orthogonal to all common shifts and all chromas constant per X.
    e=(chroma-group[inv]).reshape(-1,4)
    v=y.reshape(-1,4)
    h=(v-e).T@(v-e)/len(v)
    r=e.T@e/len(v)
    np.testing.assert_allclose(h+r,v.T@v/len(v),rtol=0.,atol=1.e-8)
    return h,r,dict(rows=len(x),unique=len(keys),singletons=int((counts==1).sum()),largest=int(counts.max()))

def best(h,r,alpha,levels):
    # In the orthogonal complement, only the Q residual can be carried over.
    mode=alpha
    if mode=='oracle':
        h=h+r
        r=np.zeros_like(r)
    elif mode=='best':
        extra=np.outer(r[:,3],r[3])/r[3,3]
        h=h+extra
        r=r-extra
    else:
        u=np.eye(4)
        u[:,3]-=alpha
        r=u@r@u.T
    cost=np.diag(r)
    limits=np.array(levels)**2
    radii=limits-cost[1:]
    if radii[0]<0.:return dict(feasible=False,reason='N1',minimum=float(np.sqrt(cost[1])))
    xmax=np.sqrt((np.sqrt(h[1,1])+np.sqrt(radii[0]))**2+cost[2])
    if xmax<levels[1]:return dict(feasible=False,reason='X',maximum=float(xmax))
    delta=np.eye(4)[:,1:]-np.eye(4)[:,:1]
    gram=delta.T@h@delta
    sol=frontier.solve(gram,radii,(0,1,2))
    z=frontier.SIGNS*np.array(sol['multipliers'])
    k=1.+z.sum()
    v=np.r_[1.,z]/k
    sq=(v@h@v)-2.*h@v+np.diag(h)+cost
    dual=cost[0]+h[0,0]+z@(np.diag(h)[1:]-radii)-(k*v)@h@v
    assert min(frontier.SIGNS*(limits-sq[1:]))>=-1.e-8
    assert abs(dual-sq[0])<1.e-8 and abs(sq[0]-cost[0]-sol['lower_squared'])<1.e-8
    return dict(feasible=True,active=sol['active'],coefficients=v.tolist(),dual=float(dual),
                alpha=alpha,rms=np.sqrt(sq).tolist(),unavoidable=float(np.sqrt(max(cost[0],0.))))

def solve(h,r):
    results={}
    for level in LEVELS:
        records=results[str(level)]={}
        for a in RESPONSE:
            row=best(h,r,a,[level,14.03,1.94])
            if a=='best'and row['feasible']:
                alpha=float(r[3]@row['coefficients']/r[3,3])
                row['alpha']=alpha
                trial=best(h,r,alpha,[level,14.03,1.94])
                np.testing.assert_allclose(trial['rms'],row['rms'],atol=1.e-9,rtol=0.)
            records[str(a)]=row
        assert records['oracle']['feasible']
        if records['best']['feasible']:
            lo=records['best']['rms'][0]
            assert lo>=records['oracle']['rms'][0]-1.e-8
            for a in RESPONSE[:-2]:
                t=records[str(a)]
                if t['feasible']:assert t['rms'][0]>=lo-1.e-8
    return results

def verify(doc):
    assert doc['inputs']==pins() and doc['phase']==0 and doc['tiles']==96
    counts=doc['counts']
    assert counts==dict(rows=1119744,unique=25951,singletons=0,largest=15288)
    h,r=(np.asarray(doc[k])for k in ('H','R'))
    for a in (h,r):
        assert np.isfinite(a).all() and np.linalg.eigvalsh(a).min()>-1.e-10
        np.testing.assert_allclose(a,a.T,atol=1.e-10,rtol=0.)
    # Change of origin from Q to X in independently collected moments.
    b=np.asarray(read('stylebound')['blocks']).mean(0)[44:47,44:47]
    shift=np.array([[0.,1.,-1.],[1.,0.,-1.],[0.,0.,0.],[0.,0.,-1.]])
    np.testing.assert_allclose(h+r,shift@b@shift.T,atol=1.e-8,rtol=0.)
    assert doc['levels']==solve(h,r)
    loc=doc['position']
    assert loc['counts']==dict(rows=1119744,unique=373248,singletons=0,largest=3)
    u,v=(np.asarray(loc[k])for k in ('H','R'))
    assert np.linalg.eigvalsh(u-h).min()>-1.e-9 and np.linalg.eigvalsh(v).min()>-1.e-9
    np.testing.assert_allclose(u+v,h+r,atol=1.e-8,rtol=0.)
    assert loc['levels']==solve(u,v)

def run(folder):
    paths=json.loads((D.parent/'koruma/pins.json').read_text())
    x,p,q,n1,n3=np.concatenate([np.stack(c.read(folder,name,paths)) for name in c.STYLES],axis=1).astype(float)
    y=np.stack((n3-x,n1-x,x-x,q-x),axis=-1)
    h,r,counts=split(x,y)
    # Each style has exactly the same X. Even a predictor using the entire
    # training input may not vary its chromatic displacement between copies.
    a,b,d=np.split(x,3)
    np.testing.assert_array_equal(a,b)
    np.testing.assert_array_equal(a,d)
    idx=np.arange(len(x))%len(a)
    pos=np.column_stack([idx>>16,(idx>>8)%256,idx%256])
    u,v,sites=split(pos,y)
    position=dict(counts=sites,H=u.tolist(),R=v.tolist(),levels=solve(u,v))
    return dict(inputs=pins(),phase=0,tiles=96,counts=counts,H=h.tolist(),R=r.tolist(),levels=solve(h,r),position=position)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==2:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('colourfloor',doc)
    doc=read('colourfloor')
    verify(doc)
    print(doc['counts'])
    for level,records in doc['levels'].items():
        for label,t in records.items():
            print(level,label,np.round(t['rms'],6)if t['feasible']else t,t.get('alpha'))
