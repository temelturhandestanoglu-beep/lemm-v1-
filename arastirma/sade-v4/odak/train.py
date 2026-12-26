"""Fit zero-intercept, channel-symmetric RGB corrections using only tile set 0."""
import json, os, sys
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/'omuz'),str(D.parent/'koruma')]
from still import st,sub

def gram(x,p,q,target):
    a,b=(p-x)*255.,(q-p)*255.
    v=255.*(x[...,0:1]+2*x[...,1:2]+x[...,2:3])*.25
    s=np.clip((v-24.)/48.,0.,1.)
    day=s*s*(3.-2.*s)
    variance=np.sum((b-a)**2,-1,keepdims=True)
    noise=variance/(12.+np.sum(a*a+b*b,-1,keepdims=True))
    features=[k for d in (a,b) for k in (d,np.broadcast_to(d.mean(-1,keepdims=True),d.shape))]
    t=(target-q)*255.
    basis=np.stack([w*f for w in (1.,day,noise,day*noise) for f in features]+[t],-1)
    basis=basis.reshape(len(t),-1,basis.shape[-1])
    return basis.swapaxes(-1,-2)@basis

def train(folder):
    batches=[]
    for name in ('standard','natural','cinematic'):
        x,p,q,_,goal=st.read(folder,name)
        batches.append(gram(*[sub(v,0) for v in (x,p,q,goal)]))
    G=np.concatenate(batches)
    assert G.shape==(96,17,17)
    result={}
    for name,n in [('plain',4),('level',8),('ratio',16),('localfit',16)]:
        w=1./(1.+G[:,-1,-1]/(108*108*3)) if name=='localfit' else np.ones(len(G))
        g=np.average(G,axis=0,weights=w)/(108*108*3)
        beta=np.linalg.solve(g[:n,:n]+.01*np.eye(n),g[:n,-1])
        coef=np.rint(beta*128)/128
        v=np.r_[coef,np.zeros(16-n),-1.]
        train_rmse=float(np.sqrt(v@G.mean(0)@v/(108*108*3)))
        result[name]=dict(coef=coef.reshape(-1,4).tolist(),unconstrained_rms=train_rmse)
        print(name,coef,train_rmse)
    return result
if __name__=='__main__':
    (D/'evidence/weights.json').write_text(json.dumps(train(Path(sys.argv[1])),allow_nan=False,indent=2)+'\n')
