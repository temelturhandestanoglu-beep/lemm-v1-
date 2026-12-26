"""Low-dimensional centre regression on one prespecified spatial group. No motion data."""
from pathlib import Path
import sys,json
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'omuz'))
from still import st,sub
from candidates import smooth,peak,grey,mix,around
def fit(src):
    # Bias-free, identical coefficients on R,G,B. Fit only where dark-colour branch contributes.
    gram=np.zeros((6,6))
    count=0
    targets=np.zeros((6,2))
    for style in ('standard','natural','cinematic'):
        x,p,q,_,goal=st.read(src,style)
        X,P,Q,G,M,N=[sub(v,0) for v in (x,p,q,goal,around(x),around(p-x))]
        a=P-X;b=Q-P
        base=.20*a+grey(.125*a+.25*b)
        mask=((X@np.array([.25,.5,.25])<=28/255.)&(np.ptp(X,axis=-1)>=9/255.)&(Q.min(-1)>2/255.)&(Q.max(-1)<253/255.))
        count+=int(mask.sum())
        na=N-a;mx=M-X
        h=.35*na+.15*mx-grey(.125*na+.15*mx)
        h*=np.minimum(1.,(1.5/255.)/np.maximum(peak(h),1e-7))
        for i,z in enumerate([G-Q-base,h]):
            r=z[mask]
            # X,A,B, independent zero-mean and common parts. Solve small 6 x 6 normal equation.
            feats=[u[mask] for u in (X,a,b)]
            A=np.stack([f for v in feats for f in (v-grey(v),np.broadcast_to(grey(v),v.shape))],-1).reshape(-1,6)
            if i==0:gram+=A.T@A
            targets[:,i]+=A.T@r.reshape(-1)
    fit=np.linalg.solve(gram,targets)
    print(count,fit)
    return dict(tiles=96,group=0,count=count,gram=gram.tolist(),targets=targets.tolist(),fit=fit.tolist(),rounded=(np.round(fit*64)/64).tolist())
if __name__=='__main__':
    (D/'evidence/fit.json').write_text(json.dumps(fit(Path(sys.argv[1])),indent=2,allow_nan=False)+'\n')
