import sys
from pathlib import Path
import numpy as np
import methods as m
raw=m.raw
def value(t,mode):
    x,A,B,u,s,other,own,trust,age,mv=t
    p,q=(A-x,other) if s==0 else (other,B-A)
    if mode=='anchor':
        a,n,b,z=parts(p,q)
        n=np.sign(p)*np.clip(np.sign(p)*n,0,1.5*abs(a))
        d=.25*(a+n)
    else:
        a,n,b,z=parts(p,q)
        d=.375*n+.125*a+z-b if mode=='ac' else .125*(n+a)+z-b+.1875*b
    return np.clip(B+u+m.clipc(d),0.,1.)
def anchor(*t):return value(t,'anchor')
def ac(*t):return value(t,'ac')
def hybrid(*t):return value(t,'hybrid')
def parts(p,q):
    a,b=[np.clip(.5*v,-.0195,.0195) for v in (p,q)]
    return a,.25*sum(m.star(a)),b,.25*sum(m.star(b))
