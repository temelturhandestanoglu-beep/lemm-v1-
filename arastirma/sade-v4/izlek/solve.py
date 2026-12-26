"""Fit a central dark residual against N3 and phase derivatives, with no V3 correction or display labels."""
from pathlib import Path
import os,sys,json
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
import numpy as np
from axis import grey,chrom
from streams import f,init,D
sys.path.insert(0,str(D.parent/'omuz'))
from still import st,sub
def build(a,b,va,vb,t):
    return np.stack([k for v in (a,b,va,vb)for k in (chrom(v),np.broadcast_to(grey(v),v.shape))]+[t],-1)
def solve(root):
    init()
    grams=np.zeros((5,9,9))
    sizes=[0]*len(grams)
    def add(i,z):
        z=z.reshape(-1,9)
        grams[i]+=z.T@z
        sizes[i]+=len(z)
    for style in ('standard','natural','cinematic'):
        x,p,q,_,goal=st.read(root,style)
        x,p,q,g=[sub(v,0) for v in (x,p,q,goal)]
        dark=(x@np.array([.25,.5,.25])<=28/255.)
        z=build(p-x,q-p,x*0,x*0,g-q)
        add(0,z[dark])
        for axis in (1,2):
            mask=np.take(dark,range(1,dark.shape[axis]),axis=axis)&np.take(dark,range(dark.shape[axis]-1),axis=axis)
            add(1,np.diff(z,axis=axis)[mask])
    # Two synthetic models, 4 development stimuli. Reference is a same-time three-step response.
    for label in ('small','sat','pan38','brake'):
        for op in f.q.MODELS:
            for phase in (0,1):
                state=None; prev=None
                for j in range(-6,24):
                    x,off,dx=f.field(label,j)
                    ref=f.light.ref(x,dx,op)
                    t,state=f.q.observed(ref,j+6,phase,op,'flicker',state)
                    if j<0:continue
                    x,p,q,_,slot,_,own=t[:7]
                    a,b=p-x,q-p
                    v=(b if slot else a)-own
                    z=build(a,b,v*(1-slot),v*slot,ref[-1]-q)
                    z=f.track(np.moveaxis(z,-1,0),off).transpose(1,2,3,0)
                    if prev is not None:add(2 if label in ('pan38','brake') else 3,z-prev)
                    prev=z
                    add(4,z)
    # Dimensionless relative error. Use the same regularization on both colour subspaces.
    G=grams/grams[:,8:9,8:9]
    models={}
    for key,w in dict(photo=[1,.5,.025,.025,.08],phase=[1,1,1,1,.25],
                      speed=[1,1,4,2,.4],joint=[1,1,.2,.2,.2]).items():
        gram=np.einsum('i,ijk->jk',w,G)
        v=np.linalg.solve(gram[:8,:8]+.01*np.eye(8),gram[:8,8])
        r=np.rint(v*64.)/64.
        err=np.r_[r,-1.]
        models[key]=dict(weights=w,coeff=v.tolist(),rounded=r.tolist(),relative_rms=np.sqrt(err@G@err).tolist())
        print(key,r,np.round(np.sqrt(err@G@err),4))
    return dict(gram=grams.tolist(),sizes=sizes,models=models)
if __name__=='__main__':
    (D/'evidence/solve.json').write_text(json.dumps(solve(Path(sys.argv[1])),allow_nan=False,indent=1)+'\n')
