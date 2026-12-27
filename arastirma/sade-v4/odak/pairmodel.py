"""CPU ablation. No neighbour RGB in the returned display formula."""
from pathlib import Path
import runpy,numpy as np
D=Path(__file__).resolve().parent
r=runpy.run_path(str(D/'recoverymodel.py'))
m=runpy.run_path(str(D/'mixmodel.py'))
norm,smooth,limit=r['norm'],r['smooth'],r['limit']
def batch(t):
    x,p,q,_,slot,other,own,trust,age,mv=t
    def shape(v):return v[...,None] if np.ndim(v)==x.ndim-1 else v
    gap=1.-np.clip(shape(trust),0.,1.)
    age=np.clip(shape(age),0.,1.)
    p=np.clip(p,0.,1.)
    q=np.clip(q,0.,1.)
    a,b=p-x,q-p
    f=b if slot else a
    u=f-own
    curve=np.minimum(a*a/np.maximum(x,6./255.),.5*abs(a))
    v=b-a-curve if slot else a+curve-b
    uu=norm(u);vv=norm(v)
    support=uu/(uu+1./255.**2)
    agree=np.maximum(0.,vv-(.5/255.)**2)/(vv+1./255.**2)
    k=1.0078125 if slot else 1.6328125
    weight=support*agree
    extra=k*weight*weight*v
    z=np.pad(u,((1,1),(1,1),(0,0)),mode='edge')
    around=(z[1:-1,:-2],z[1:-1,2:],z[:-2,1:-1],z[2:,1:-1])
    scores=[smooth(.2,.8,2.*(w*u).sum(-1,keepdims=True)/(uu+norm(w)+(.125/255.)**2)) for w in around]
    h=np.minimum(scores[0],scores[1])
    j=np.minimum(scores[2],scores[3])
    axis,cross=np.maximum(h,j),np.minimum(h,j)
    power=np.maximum.reduce([norm(w) for w in around])
    local=1.-smooth(2.25,9.,power/(uu+1./255.**2))
    d=r['settled'](x,p,q)
    light=np.clip(.55*f,-14/255.,14/255.)+.30*f+9.5*(1.-smooth(30/255.,60/255.,np.mean(x,-1,keepdims=True)))*np.clip(f,-18/255.,18/255.)**2
    def put(gain):
        y=d+np.where(np.asarray(gap)>=1.,0.,(1.-age)*gain*extra)
        return q+limit(q,y+gap*(light-y))
    arc=m['pic'](x,p,q,slot=slot,gap=gap)['arc']
    curved=q+limit(q,arc-q+(1.-age)*(1.-gap)*axis*extra)
    return dict(bridge=put(0.),settle=put(1.),axispair=put(axis),crosspair=put(cross),
                localpair=put(local),arcpair=curved)
