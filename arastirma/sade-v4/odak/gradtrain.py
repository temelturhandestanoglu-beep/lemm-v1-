"""Gradient-aware objective. Training targets are NVIDIA N3 and constant background response."""
import json, os, sys
from pathlib import Path
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[key]='1'
import numpy as np
D=Path(__file__).resolve().parent
root=D.parent
sys.path[:0]=[str(root/'omuz'),str(root/'izlek'),str(root/'eksen')]
from still import st,sub
import stage,filament,transverse,oblique
stage.f,stage.h,stage.o=filament,transverse,oblique
stage.d=filament.load(root/'bagimsiz/directional.py')
stage.d.q=stage.d.load(root/'koruma/quiet/quiet.py','grad_quiet')

def features(x,p,q,target):
    a,b=(p-x)*255.,(q-p)*255.
    level=(x[...,0:1]+2*x[...,1:2]+x[...,2:3])*(255./4.)
    s=np.clip((level-24.)/48.,0.,1.)
    day=s*s*(3.-2.*s)
    noise=np.sum((b-a)**2,-1,keepdims=True)/(12.+np.sum(a*a+b*b,-1,keepdims=True))
    signals=[k for d in (a,b) for k in (d,np.broadcast_to(d.mean(-1,keepdims=True),d.shape))]
    return np.stack([w*f for w in (1.,day,noise,day*noise) for f in signals]+[(target-q)*255.],-1)

def stats(folder):
    grams=np.zeros((3,17,17))
    sizes=[0]*3
    def add(i,z):
        r=z.reshape(-1,17)
        sizes[i]+=len(r)
        grams[i]+=r.T@r
    for name in ('standard','natural','cinematic'):
        x,p,q,_,goal=st.read(folder,name)
        x,p,q,goal=[sub(v,0) for v in (x,p,q,goal)]
        dark=(x@np.array([.25,.5,.25]))<=.105
        basis=features(x,p,q,goal)
        assert basis.shape[:3]==(32,108,108)
        # Downweight bright, high-error tiles without measuring V3.
        weight=(1.+(basis[...,-1]**2).mean((1,2,3)))**(-.5)
        add(0,basis*weight[:,None,None,None,None])
        for axis in (1,2):
            mask=np.moveaxis(dark,axis,0)
            z=np.moveaxis(basis,axis,0)
            add(1,np.diff(z,axis=0)[mask[:-1]&mask[1:]])
    for suite in ('filament','transverse'):
        for op in stage.d.q.MODELS:
            for phase in (0,1):
                data,_,_=stage.replay(suite,op,phase)
                # Ignore display references. The only training target is a stationary centre.
                x,p,q=np.moveaxis(data[...,:3,:],-2,0)
                np.testing.assert_array_equal(x,np.broadcast_to(x[:1],x.shape))
                z=features(x,p,q,x)
                add(2,np.diff(z[:,:,1:],axis=0))
    return grams,sizes

def train(folder):
    grams,sizes=stats(folder)
    fit=grams/grams[:,-1:,-1:]
    result={}
    for name,weights in dict(grad=[1,.65,0],track=[1,.65,.25],tangent=[1,.65,1.5],firm=[1,.65,6.]).items():
        g=np.einsum('i,ijk->jk',weights,fit)
        coef=np.rint(128*np.linalg.solve(g[:16,:16]+.002*np.eye(16),g[:16,-1]))/128
        v=np.r_[coef,-1.]
        result[name]=dict(coef=coef.reshape(4,4).tolist(),weights=weights,
                          relative_rms=np.sqrt(v@fit@v).tolist())
        print(name,coef, np.round(result[name]['relative_rms'],4),flush=True)
    return result,dict(gram=grams.tolist(),samples=sizes)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    weights,stats0=train(Path(sys.argv[1]))
    for name,data in [('gradweights',weights),('gradstats',stats0)]:
        (D/'evidence'/(name+'.json')).write_text(json.dumps(data,allow_nan=False,indent=1)+'\n')
