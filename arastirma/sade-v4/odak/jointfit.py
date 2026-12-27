"""Fit a direction using only signed image differences from the 96 training tiles."""
import os,sys,json,hashlib
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
import numpy as np
D=Path(__file__).resolve().parent
def features(x,p,q):
    s=q-x
    t=(q-p)-(p-x)
    v=np.clip((x@np.array([.25,.5,.25],dtype=x.dtype)-24/255.)*(255/48.),0.,1.)[...,None]
    day=v*v*(3.-2.*v)
    peak=np.max(abs(s),-1,keepdims=True)
    h=s*np.maximum(0.,1.-(8./255.)/np.maximum(peak,1.e-6))
    def pair(a):return [a,np.broadcast_to(a.mean(-1,keepdims=True),a.shape)]
    return pair(s)+pair(t)+pair(day*s)+pair(day*t)+pair(h)+pair(day*h)

def train(folder):
    sys.path[:0]=[str(D.parent/'omuz'),str(D.parent/'koruma')]
    from still import st,sub
    moments=np.zeros((3,16,16))
    for style in ('standard','natural','cinematic'):
        x,p,q,n1,n3=[sub(v,0)for v in st.read(folder,style)]
        assert x.shape==(32,108,108,3)
        for k in range(0,len(x),4):
            r=slice(k,k+4)
            t=features(x[r],p[r],q[r])
            z=np.stack(t+[(n1-q)[r],(n3-q)[r],(x-q)[r],(p-q)[r]],axis=-1)*255.
            common=z.mean(-2,keepdims=True)
            for i,f in enumerate((z,z-common,np.concatenate([np.diff(z,axis=j).reshape(-1,16) for j in [1,2]]))):
                a=f.reshape(-1,16)
                moments[i]+=a.T@a/len(a)/24.
    return moments
def solve(m,idx,align,edge=1.,opponent=.5):
    # A symmetric zero-intercept RGB map. N1 and N3 are independent reference captures.
    g=m[0]+opponent*m[1]+edge*m[2]
    a=g[:12,:12]+align*m[0,:12,:12]+np.eye(12)*.005
    rhs=g[:12,13]+align*m[0,:12,12]
    weights=np.zeros(12)
    weights[idx]=np.linalg.solve(a[np.ix_(idx,idx)],rhs[idx])
    return np.rint(weights*256.)/256.
def measure(w,m):
    def rm(i,k=0):
        v=np.r_[w,np.zeros(4)]
        if i is not None:v[i]=-1.
        return np.sqrt(v@m[k]@v)
    return [rm(-4),rm(-3),rm(-2),rm(None),rm(-3,2),rm(-3,1)]
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    m=train(Path(sys.argv[1]))
    (D/'evidence/jointmoments.json').write_text(json.dumps(dict(matrix=m.tolist(),
         inputs={str(p.relative_to(D.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                 [Path(__file__).resolve(),D.parent/'omuz/still.py',D.parent/'koruma/settled.py',D.parent/'koruma/pins.json']},
         tiles=96,phase=0),indent=1,allow_nan=False)+'\n')
    for k in [8,12]:
        for lam in (0.,.25,.5,.625,.75,1.,1.25):
            print(k,lam,np.round(measure(solve(m,list(range(k)),lam),m),4))
