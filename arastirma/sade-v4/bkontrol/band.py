"""Constrained DC response. A broad perturbation that changes B and its neighbours
by the same amount ideally drops out of (near_B - mid_B) before clipping.
Use only calibration and selection tiles of the Standard source for selection."""
import anchor as a,methods as m
import numpy as np, json, sys
from pathlib import Path

def parts(p,q):
    ap=np.clip(.5*p,-.0195,.0195);bq=np.clip(.5*q,-.0195,.0195)
    return ap,.25*sum(m.star(ap)),bq,.25*sum(m.star(bq))
def choose(data):
    x,A,B,n1,n3=a.st.read(data,'standard')
    u=a.st.boost(x,A,B)
    z=B+u
    p,n,q,b=[a.tile(f,[2]).ravel().astype('f')*255. for f in parts(A-x,B-A)]
    r=a.tile((z-n3)*255,[2]).ravel().astype('f')
    # Deterministic subset of channels, validation only, no additional scenes.
    p,n,q,b,r=[v[::7] for v in [p,n,q,b,r]]
    scores=[]
    for af in (0.,.125,.25,.375,.5,.625,.75):
        for ac in (-.5,-.25,-.125,0.,.125,.25,.375):
            if not .15<=af+ac<=.55:continue
            for bf in (0.,.25,.5,.75,1.):
                for dc in (0.,.0625,.125,.1875):
                    if dc+af+ac>.65:continue
                    err=r+np.clip(af*n+ac*p+bf*(b-q)+dc*q,-2,2)
                    scores.append([float(np.sqrt(np.mean(err**2))),af,ac,bf,dc])
    winners=[min(t for t in scores if t[-1]==dc) for dc in (0.,.0625,.125,.1875)]
    return winners
if __name__=='__main__':
    data=Path(sys.argv[1])
    winners=choose(data)
    print('LOCK',winners,flush=True)
    out=dict(winners=winners)
    for style in ('standard','natural','cinematic'):
        x,A,B,n1,n3=a.st.read(data,style)
        u=a.st.boost(x,A,B);z=B+u
        p,n,q,b=parts(A-x,B-A)
        r=out[style]=dict(V3=a.st.score(z,n1,n3,z),raw=a.st.score(a.st.cross(x,A,B,u),n1,n3,z))
        for _,af,ac,bf,dc in winners:
            y=np.clip(z+m.clipc(af*n+ac*p+bf*(b-q)+dc*q),0,1)
            a.score(r,str(dc),y,n1,n3,z)
        print(style,[round(v['preserved_gain_pct'],1) for k,v in r.items() if k not in ('V3','raw')],flush=True)
    Path('band.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
