"""Fit the same centre-only response, balancing level, spatial derivative and temporal gain."""
from pathlib import Path
from fit import D,st,np,sys,json,sub,smooth,peak,grey,mix
def features(x,a,b):
    stack=[]
    for v in (x,a,b):
        center=np.broadcast_to(grey(v),v.shape)
        stack.extend((v-center,center))
    return np.stack(stack,-1)
def calibrate(folder):
    gram=np.zeros((3,7,7))
    counts=np.zeros(3,dtype=np.int64)
    def reg(i,mat):
        r=mat.reshape(-1,7)
        gram[i]+=r.T@r
        counts[i]+=len(r)
    for style in ('standard','natural','cinematic'):
        x,p,q,_,g=st.read(folder,style)
        X,P,Q,G=[sub(v,0)for v in (x,p,q,g)]
        a=P-X;b=Q-P
        dark=X@np.array([.25,.50,.25])<=28/255.
        dc=.20*a+grey(.125*a+.25*b)
        base=(.625*b-.075*a-np.clip(.625*(b-a),-1.5/255.,1.5/255.))*.5
        w=smooth(3.25/255.,9./255.,np.ptp(X,axis=-1,keepdims=True))
        mat=np.concatenate([w[...,None]*features(X,a,b),(G-Q-mix(base,dc,w))[...,None]],-1)
        reg(0,mat[dark])
        for axis in (1,2):
            # Exclude bright pairs, not just the transitions.
            mask=(np.take(dark,range(1,dark.shape[axis]),axis=axis)&np.take(dark,range(dark.shape[axis]-1),axis=axis))
            reg(axis,np.diff(mat,axis=axis)[mask])
    unit=np.array([g/c for g,c in zip(gram,counts)])
    table={}
    for label,alpha,beta in [('grain',4.,0.),('texture',16.,0.),('balance',4.,1.),('steady',4.,4.)]:
        h=unit[0]+alpha*(unit[1]+unit[2])/2
        # An independent one-code colour perturbation on A or B at constant X.
        # Preserve the common part. Penalize sensitivity of the dark settled response.
        for k,gain in ((2,1.2),(4,1.0)):
            v=np.zeros(7);v[k]=1.;v[-1]=-gain
            h+=beta*2./(3.*255.**2)*np.outer(v,v)
        z=np.linalg.solve(h[:6,:6],h[:6,6])
        table[label]=dict(alpha=alpha,beta=beta,coeff=z.tolist(),rounded=(np.rint(64*z)/64).tolist())
    print([(k,v['rounded'])for k,v in table.items()])
    return dict(models=table,observations=counts.tolist(),gram=gram.tolist())
if __name__=='__main__':
    (D/'evidence/joint.json').write_text(json.dumps(calibrate(Path(sys.argv[1])),indent=2,allow_nan=False)+'\n')
