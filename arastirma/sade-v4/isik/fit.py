"""Calibrate a compact contrast correction on the pre-existing calibration pixels. No mask from a Vulkan fixture."""
from picture import *
import anchor
def reference(data,s):
    x,a,b,n1,n3=st.read(data,s);z=b+st.boost(x,a,b)
    def tile(v):return anchor.tile(v,[0,1])[::13]*255
    h=.25*sum(m.star(x))
    p,n,q,w=mix.parts(a-x,b-a)
    return [tile(t) for t in (x,h,a,b,p,n,q,w,n1,n3,z)]
def design(t):
    x,h,a,b,p,n,q,z,n1,n3,base=t
    l=x@np.array([.25,.50,.25])
    y=(n3-base)
    D=np.stack([p,q,n-p,z-q,x-h,(a-x)*.5-p,(b-a)*.5-q],-1)
    return D.reshape(-1,D.shape[-1]),y.ravel(),np.repeat(l,3)
def fit(D,y,r):
    # fit clipped result directly by updating on the current active set
    c=np.linalg.solve(D.T@D+len(y)*.01*np.eye(D.shape[1]),D.T@y)
    for _ in range(10):
        z=D@c
        ok=abs(z)<2.
        a=D[ok];b=y[ok]
        c=.55*c+.45*np.linalg.solve(a.T@a+len(y)*r*np.eye(a.shape[1]),a.T@b)
    return c
def main(data):
    train=[design(reference(data,s)) for s in ('standard','natural','cinematic')]
    D,y,l=[np.concatenate(f,axis=0) for f in zip(*train)]
    results={}
    for name,mask in [('full',l>=0),('dark',l<=27),('lit',l>27),('verydark',l<14)]:
        d=D[mask];b=y[mask];res=results[name]={}
        for cols in ([0,1,2,3],[0,1,2,3,4],[0,1,2,3,4,5,6],[0,1,2,4],[0,1],[0,1,3],[0,1,2,3,5,6]):
            c=fit(d[:,cols],b,.018);co=np.zeros(D.shape[-1]);co[cols]=c
            def rms(delta):return float(np.mean((b-np.clip(delta,-2,2))**2)**.5)
            r=res[str(cols)]={'old':rms(d[:,:4]@np.array([.25,.1875,.125,1.])),'new':rms(d@co),'coeff':co.tolist()}
            print(name,*(round(r[k],4) for k in ['old','new']),np.round(co,3))
    Path('fit.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main(Path(sys.argv[1]))
