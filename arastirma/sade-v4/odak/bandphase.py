"""Integrate a hypothetical common quantizer offset. Do not modify the display."""
from pathlib import Path
import sys
import numpy as np
from summary import read,write,sha,D
import bandsteps as s


def jumps(old,new):
    z=new-old
    return np.maximum(abs(z[...,0]-z[...,1]),abs(z[...,2]-z[...,1]))


def integral(a,b):
    # 0 <= u < 1. A code changes only at u = 1 - fract(code).
    # The two methods and both instants share the offset, including the green axis.
    n,m,c=a.shape
    assert a.shape==b.shape and c==3
    edges=1.-np.mod(np.concatenate((a,b),axis=-1),1.)
    pts=np.concatenate((np.zeros((n,m,1)),edges,np.broadcast_to(edges[:,:1],edges.shape),
                        np.ones((n,m,1))),-1)
    pts.sort(axis=-1)
    lengths=np.diff(pts,axis=-1)
    offset=(.5*(pts[:,:,1:]+pts[:,:,:-1]))[...,None]
    def event(x,y):
        return jumps(np.floor(x[:,:,None]+offset),np.floor(y[:,:,None]+offset))
    stable=event(a[:,:1],b[:,:1])==0.
    probability=np.sum(lengths*(stable&(event(a,b)>1.)),axis=-1)
    mass=np.sum(lengths*stable,axis=-1)
    np.testing.assert_array_equal(mass,np.broadcast_to(mass[:,:1],mass.shape))
    assert (probability>=0.).all() and (probability<=mass).all() and (mass<=1.).all()
    return probability,mass[:,0]


def run(folder):
    x,p,q=s.sample(folder)
    base=s.evaluate(x,p,q)
    out=[]
    code=lambda z:z.astype(np.float16).astype(float)*255.
    for chan in range(3):
        for move in [-1,1]:
            u=p.copy()
            u[:,1,1,chan]+=move
            k=u[:,1,1,chan]
            ok=(k>=0)&(k<=255)
            old=code(base[ok])
            new=code(s.evaluate(x[ok],u[ok],q[ok]))
            step=jumps(np.rint(old),np.rint(new))
            at_half=(step[:,:1]==0)&(step>1.)
            prob,stable=[np.concatenate(z)for z in zip(*(integral(old[i:i+2048],new[i:i+2048])
                         for i in range(0,len(old),2048)))]
            out.append((at_half,prob,stable,(step[:,0]==0)))
    at_half,prob,stable,zero=[np.concatenate(z)for z in zip(*out)]
    return dict(inputs={**s.sources(),'bandphase.py':sha(D/'bandphase.py'),'steps':sha(D/'evidence/bandsteps.json')},
                names=s.NAMES,n=len(prob),stable=int(zero.sum()),new=at_half.sum(0).tolist(),
                integrated_stable=float(stable.sum()),expected=prob.sum(0).tolist(),
                possible=(prob>0.).sum(0).tolist(),persistent=(prob==1.).sum(0).tolist(),
                masked=((prob>0.)&~at_half).sum(0).tolist(),ties=((prob==0.)&at_half).sum(0).tolist())


def verify(doc):
    ref=read('bandsteps')['groups']['P/all']
    assert doc['names']==s.NAMES and doc['inputs']=={**s.sources(),'bandphase.py':sha(D/'bandphase.py'),
                                                       'steps':sha(D/'evidence/bandsteps.json')}
    for k in ('n','stable','new'):assert doc[k]==ref[k]
    assert 0.<doc['integrated_stable']<=doc['n']
    assert doc['possible'][0]==0
    for i in range(len(doc['names'])):
        assert 0<=doc['persistent'][i]<=doc['expected'][i]<=doc['possible'][i]<=doc['n']
        assert doc['new'][i]-doc['ties'][i]==doc['possible'][i]-doc['masked'][i]


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)>1:
        doc=run(Path(sys.argv[1]))
        verify(doc)
        write('bandphase',doc)
    result=read('bandphase')
    verify(result)
    for k,v in result.items():
        if k!='inputs':print(k,v)
