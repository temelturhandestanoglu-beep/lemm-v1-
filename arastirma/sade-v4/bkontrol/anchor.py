"""Does the extra term need B? Compare a bounded A-only proxy to an X-only ceiling."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import sys, json
from pathlib import Path
import methods as m
import settled as st
import numpy as np
ROOT=Path(__file__).resolve().parent
def estimates(x,p):
    mid=np.clip(.5*p,-.0195,.0195)
    near=.25*sum(m.star(mid))
    s=np.sign(p)
    return mid, s*np.clip(s*near,0,1.5*abs(mid))
def design(x):
    u=x-.5
    n=.25*sum(m.star(x))
    d=x-n
    return np.concatenate([np.ones_like(u[...,:1]),u,u*u,u*np.roll(u,1,2),d,abs(d)],axis=2)
def tile(a,s):
    i,j=np.indices((8,16))
    return a[:960].reshape(8,120,16,120,-1).swapaxes(1,2)[:,:,6:114,6:114][np.isin((j+2*i)%4,s)].reshape(-1,a.shape[-1])
def test(x,a,b,n1,n3):
    u=st.boost(x,a,b)
    base=b+u
    center,near=estimates(x,a-x)
    r=tile(255*(base-n3),[2])
    c,n=tile(center*255,[2]),tile(near*255,[2])
    runs=[]
    for f in (0.,.25,.5,.75,1.):
        for h in (-.5,-.25,0.,.25,.5):
            d=np.clip(f*n+h*c,-2,2)
            runs.append((float(np.sqrt(np.mean((r+d)**2))),f,h))
    win=min(runs)
    print('best',win,'V3',np.sqrt(np.mean(r**2)))
    # Memory bounded row by row extraction for the calibration set.
    d=design(x.astype(np.float32));xx=tile(d,[0,1]).astype(np.float64)
    yy=tile(255*(n3-base),[0,1])
    coeff=np.linalg.solve(xx.T@xx+len(xx)*.0005*np.eye(xx.shape[1]),xx.T@yy)
    return dict(choice=list(win[1:]),grid=runs,coeff=coeff.tolist())
def score(sets,name,y,n1,n3,b):
    d=st.score(y,n1,n3,b)
    g=sets['V3']['N3']-sets['raw']['N3']
    d['preserved_gain_pct']=100*(sets['V3']['N3']-d['N3'])/g
    sets[name]=d
def validate(style,data,p):
    x,a,b,n1,n3=st.read(data,style)
    u=st.boost(x,a,b);z=b+u
    out=dict(V3=st.score(z,n1,n3,z),raw=st.score(st.cross(x,a,b,u),n1,n3,z))
    center,near=estimates(x,a-x)
    f,h=p['choice']
    for name,d in [('anchor',f*near+h*center),('constant',.84*near-.46*center)]:
        score(out,name,np.clip(z+m.clipc(d),0,1),n1,n3,z)
    y=design(x.astype(np.float32))@np.array(p['coeff'])
    score(out,'image',np.clip(z+m.clipc(y/255.),0,1),n1,n3,z)
    print(style,out,flush=True)
    return out
if __name__=='__main__':
    data=Path(sys.argv[1])
    z=test(*st.read(data,'standard'))
    z['styles']={s:validate(s,data,z) for s in ('standard','natural','cinematic')}
    Path('anchor.json').write_text(json.dumps(z,indent=2,allow_nan=False)+'\n')
