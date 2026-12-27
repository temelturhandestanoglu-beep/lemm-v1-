"""Train only on procedural frames. No display reference or benchmark labels."""
from pathlib import Path
import json,hashlib,runpy,os
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):os.environ[k]='1'
import numpy as np
import residualmodel as model
D=model.D
proxy=D.parent/'koruma/quiet/quiet.py'
op=runpy.run_path(str(proxy))['model']
SEED=351731
def sequence(rng,i):
    y,x=np.indices((28,36))
    level=rng.uniform(10,46) if i%8<4 else rng.uniform(36,130)
    wall=(rng.uniform(.6,1.4,3)*level+rng.normal(0,rng.uniform(1,12),(*x.shape,1)))/255.
    pigment=rng.uniform(.04,.98,3)
    for k in range(10):
        if i%4==0:out=wall if k not in (2,3,4) else pigment+.35*wall
        if i%4==1:
            bars=((x+2*y-4*k)%23)<3
            out=np.where(bars[...,None],pigment,wall)
        if i%4==2:out=wall*(1.+.9*np.cos(k*1.6))+(pigment*.45 if k==5 else 0.)
        if i%4==3:out=np.roll(wall,(k//2,k%5),(0,1))
        yield np.clip(out,0.,1.)
def collect():
    rng=np.random.default_rng(SEED)
    grams=np.zeros((2,2,9,9))
    count=np.zeros(2,dtype=int)
    for i in range(32):
        kind=('wide','fine')[(i//8)%2]
        old=None
        for k,x in enumerate(sequence(rng,i)):
            first=op(x,kind)
            second=op(first,kind)
            if old is None:old=[first-x,second-first]
            slot=(k+i//16)%2
            p=first if slot==0 else np.clip(x+old[0],0.,1.)
            q=op(p,kind) if slot else np.clip(p+old[1],0.,1.)
            a,b=p-x,q-p
            f=b if slot else a
            u=f-old[slot]
            old[slot]=f
            target=second+model.limit(second,model.settled(x,first,second))
            diff=target-q-model.settled(x,p,q)
            fields=model.features(u,b-a if slot else a-b)
            feat=[s for z in fields for s in (z,np.broadcast_to(z.mean(-1,keepdims=True),z.shape))]
            data=np.stack([*feat,diff],-1)[2:-2,2:-2]*255.
            count[slot]+=data.shape[0]*data.shape[1]
            norm=np.sqrt(1.+(data[...,:2]**2).mean((-2,-1)))
            for j,z in enumerate((data,data/norm[...,None,None])):
                r=z.reshape(-1,9)
                grams[slot,j]+=r.T@r
    return count,grams

def train():
    count,grams=collect()
    weights,losses={},{}
    for name,cols,j in [('flux',[0,2],0),('orient',[0,2,4,6],0),('split',list(range(8)),0),('equal',list(range(8)),1)]:
        weights[name],losses[name]=[],[]
        for slot in (0,1):
            m=grams[slot,j]
            a=m[np.ix_(cols,cols)]
            beta=np.zeros(9)
            beta[cols]=np.rint(128*np.linalg.solve(a+np.eye(len(cols))*np.trace(a)*1.e-4,m[cols,-1]))/128.
            weights[name].append(beta[:8].reshape(4,2).tolist())
            beta[-1]=-1.
            losses[name].append([float(np.sqrt((beta@z@beta)/z[-1,-1]))for z in grams[slot]])
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    inputs={str(p.relative_to(D.parent)):sha(p)for p in [Path(__file__).resolve(),D/'residualmodel.py',D/'echomodel.py',proxy,D/'evidence/weights.json',D/'evidence/gradweights.json']}
    out=dict(seed=SEED,counts=count.tolist(),grams=grams.tolist(),weights=weights,relative_rms=losses,inputs=inputs)
    model.path.write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')
    print(count,losses)
if __name__=='__main__':train()
