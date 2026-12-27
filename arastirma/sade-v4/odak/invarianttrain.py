"""Fit only with training subset zero, excluding the intermediate phase completely."""
import json,os,sys
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
D=Path(__file__).resolve().parent
def basis(x,q):
    d=q-x
    mean=lambda v:np.broadcast_to(v.mean(-1,keepdims=True),v.shape)
    w=np.clip(((x[...,0:1]+2*x[...,1:2]+x[...,2:3])*(255./4.)-24.)/48.,0.,1.)
    w=w*w*(3.-2.*w)
    power=(d*d).sum(-1,keepdims=True)
    s=power/(power+(.0625**2))
    c=np.minimum(d*d/np.maximum(x,6/255.),.5*abs(d))
    v=(d,mean(d),w*d,w*mean(d))
    k=(c,mean(c),w*c,w*mean(c))
    return v+tuple(s*r for r in v)+k
def train(folder):
    sys.path[:0]=[str(D.parent/'omuz'),str(D.parent/'koruma')]
    from still import st,sub
    accum=np.zeros((13,13))
    for name in ('standard','natural','cinematic'):
        x,_,q,_,goal=st.read(folder,name)
        x,q,goal=[sub(v,0) for v in (x,q,goal)]
        assert x.shape==(32,108,108,3)
        z=255.*np.stack((*basis(x,q),goal-q),-1).reshape(-1,13)
        accum+=z.T@z
    G=accum/(96*108*108*3)
    out={}
    for name,ids in dict(netgain=[0],potential=[0,1],bend=[0,2],combined=[0,1,2]).items():
        selected=[4*i+k for i in ids for k in range(4)]
        a=G[np.ix_(selected,selected)]
        beta=np.linalg.solve(a+.01*np.eye(len(selected)),G[selected,-1])
        weights=np.zeros(12)
        weights[selected]=np.rint(128*beta)/128
        out[name]=weights.tolist()
        print(name,weights.tolist())
    return out
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    (D/'evidence/invariantweights.json').write_text(json.dumps(train(Path(sys.argv[1])),allow_nan=False,indent=1)+'\n')
