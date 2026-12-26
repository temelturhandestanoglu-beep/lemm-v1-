"""Diagnostic A-only correction. Does not train or extract the reference network."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import methods as m
import numpy as np,json,sys
from pathlib import Path
def feat(x,p,d):
    a=255*np.clip(.5*p,-.0195,.0195);n=.25*sum(m.star(a))
    v=[a,n]
    if d>0:
        u=(x-.5)*2
        v.extend([n*u,a*u])
    if d>1:
        e=255*(x-.25*sum(m.star(x)))
        v.extend([np.clip(e,-12,12),np.minimum(abs(e),12)*a/12])
    if d>2:
        v.extend([n*np.roll(u,-1,2),a*np.roll(u,1,2),a*abs(a)*.2])
    return np.concatenate(v,axis=2)
def train(data):
    import anchor as lab
    x,A,B,n1,n3=lab.st.read(data,'standard');u=lab.st.boost(x,A,B)
    target=255*(n3-B-u)
    y=lab.tile(target,[0,1]);z=lab.tile(target,[2])
    grid=[]
    for dim in range(4):
        xx=feat(x.astype('f'),(A-x).astype('f'),dim)
        X=lab.tile(xx,[0,1]).astype(float);V=lab.tile(xx,[2]).astype(float)
        A1=X.T@X;A2=X.T@y
        for reg in (.001,.01,.1,1.):
            weights=np.linalg.solve(A1+reg*len(X)*np.eye(X.shape[1]),A2)
            loss=float(np.sqrt(np.mean((z-np.clip(V@weights,-2,2))**2)))
            grid.append((loss,dim,reg,weights.tolist()))
        del X,V,xx
    loss,dim,reg,w=min(grid)
    return dict(grid=[r[:3] for r in grid],dim=dim,reg=reg,weights=w)
def predict(x,p,coef):
    return np.clip(feat(x,p,coef['dim'])@np.asarray(coef['weights']),-2,2)/255.
if __name__=='__main__':
    import anchor as lab
    data=Path(sys.argv[1]);coef=train(data);out={'fit':coef}
    print('locked',coef['dim'],coef['reg'],flush=True)
    for k in ('standard','natural','cinematic'):
        x,A,B,n1,n3=lab.st.read(data,k);u=lab.st.boost(x,A,B)
        z=B+u
        r=out[k]=dict(V3=lab.st.score(z,n1,n3,z),raw=lab.st.score(lab.st.cross(x,A,B,u),n1,n3,z))
        y=np.clip(z+predict(x,A-x,coef),0,1)
        lab.score(r,'predict',y,n1,n3,z)
        print(k,r['predict'],flush=True)
    Path('fit.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
