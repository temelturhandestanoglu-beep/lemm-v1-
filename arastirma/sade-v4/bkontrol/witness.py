"""CPU only. B can disagree with its own history when its A input is wrong."""
import methods as m,mix
import numpy as np
ac=mix.ac
hybrid=mix.hybrid
def guard(args,f,damp=False):
    x,A,B,u,s,other,own,tr,age,mv=args
    original=f(*args)
    if s==0:return original
    fresh=B-A
    e=m.peak(fresh-own)
    change=m.smooth(.20/255.,2.0/255.,e)[...,None]
    suspect=fresh-other
    w=change*m.smooth(2/255.,8/255.,m.peak(suspect))[...,None]
    repaired=0. if damp else m.clipc(.28*suspect)
    return np.clip(original*(1-w)+(B+u+repaired)*w,0,1)
def corrected(*args):return guard(args,ac)
def reduced(*args):return guard(args,ac,True)
def tuned(*args):return guard(args,hybrid)
def muted(*args):return guard(args,hybrid,True)
