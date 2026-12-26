"""Reproduce old failure before adding the guards. Expected to fail for raw."""
import sys, numpy as np
from quiet.quiet import boost
import model
def check(fn):
    x=np.full((20,24,3),.38)
    a=x+.05; b=a+.031; u=boost(x,a,b)
    t=np.ones(x.shape[:2]); age=0*t
    t[10,10]=0; age[10,10]=1
    y=fn(x,a,b,u,0,b-a,a-x,t,age,np.zeros((*t.shape,2)))
    e=np.abs(y-(b+u))*255
    assert np.max(e[:3])>1,'no measurable intervention in valid area'
    print('center and neighbor deviation',e[10,10,0],e[10,11,0],flush=True)
    assert not e[10,10].any() and not e[10,11].any(),'untrusted new area affected'
if __name__=='__main__':
    check(getattr(model,sys.argv[1] if len(sys.argv)>1 else 'raw'))
