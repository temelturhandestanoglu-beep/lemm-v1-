"""Can we remove neighbour-B leakage altogether? Fit a sign-constrained response."""
import sys,json
from pathlib import Path
import anchor as a,methods as m
from band import parts
import numpy as np
def search(data):
    x,A,B,n1,n3=a.st.read(data,'standard');u=a.st.boost(x,A,B)
    # No neighbouring B or positive B slope allowed. Selection area, every seventh value.
    p,n,b,_=parts(A-x,B-A)
    r,p,n,b=[a.tile(v*255,[2]).reshape(-1)[::7].astype('f') for v in (B+u-n3,p,n,b)]
    rows=[]
    for af in (0.,.25,.5,.75,1.,1.25,1.5):
        for ac in (-1.25,-1.,-.75,-.5,-.25,0.,.25,.5):
            for bc in (0.,-.125,-.25,-.5):
                if not .15<=af+ac+bc<=.76:continue
                error=r+np.clip(af*n+ac*p+bc*b,-2,2)
                rows.append((float(np.sqrt(np.mean(error**2))),af,ac,bc))
    return min(rows)
def formula(p,n,b,co):
    _,af,ac,bc=co
    return m.clipc(af*n+ac*p+bc*b)
def render(args,co,guard):
    x,A,B,u,s,other,own,tr,age,mv=args
    p,q=(A-x,other) if s==0 else (other,B-A)
    ap,n,b,_=parts(p,q)
    delta=formula(ap,n,b,co)
    if guard and s==1:
        w=m.smooth(.2/255.,2/255.,m.peak(q-own))*m.smooth(2/255.,8/255.,m.peak(q-p))
        delta=delta*(1-w[...,None])+m.clipc(.28*(q-p))*w[...,None]
    return np.clip(B+u+delta,0,1)
if __name__=='__main__':
    data=Path(sys.argv[1]);co=search(data)
    print('selected',co,flush=True)
    out=dict(co=co)
    for k in ('standard','natural','cinematic'):
        x,A,B,n1,n3=a.st.read(data,k);u=a.st.boost(x,A,B)
        z=B+u;ap,n,b,_=parts(A-x,B-A)
        r=out[k]=dict(V3=a.st.score(z,n1,n3,z),raw=a.st.score(a.st.cross(x,A,B,u),n1,n3,z))
        y=np.clip(z+formula(ap,n,b,co),0,1)
        a.score(r,'nospill',y,n1,n3,z)
        print(k,r['nospill'],flush=True)
    Path('nospill.json').write_text(json.dumps(out,indent=2)+'\n')
