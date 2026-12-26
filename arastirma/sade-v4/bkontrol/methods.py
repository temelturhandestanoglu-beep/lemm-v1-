"""CPU proxies for four-neighbour display paths. No scene labels or fault signals."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'koruma'))
from model import star,smooth,largest,raw,blend
def peak(x):
    return abs(x).max(axis=2)
def clipc(x):
    return np.clip(x,-2/255.,2/255.)
def delta(args,mode):
    x,a,b,u,slot,other,own,trust,age,mv=args
    # For real shader values p and q are pre-Look contributions.
    fresh=(a-x if slot==0 else b-a)
    p,q=(fresh,other) if slot==0 else (other,fresh)
    r=q-.8*p
    adj=.25*sum(star(r))
    diff=r-adj
    support=1.-smooth(6/255.,18/255.,peak(p-.25*sum(star(p))))
    isolated=smooth(3/255.,9/255.,peak(diff))*support
    z=.25*sum(star(np.clip(.5*q,-.0195,.0195)))
    sign=np.sign(u)
    u4=clipc(.84*sign*np.clip(sign*z,0,1.5*np.abs(u))-.46*u)
    e=fresh-own
    change=peak(e)
    mix=(1.-smooth(1/255.,5/255.,largest(change)))[...,None]
    base=mix*u4+(1.-mix)*clipc(.38*u)
    # In this reduced display probe g_new is absent and fixed to zero.
    fix=clipc(-.35*diff)
    if mode=='balanced':
        # Compensate low-amplitude interpolation only when each measured
        # pass agrees with its own history. Fade out for large changes.
        gain=(.50 if slot==0 else .25)*(1.-smooth(2/255.,6/255.,change))
        base=clipc(base+gain[...,None]*e)
        broad=smooth(6/255.,12/255.,peak(r))
        fix=fix*(1.-broad[...,None])+clipc(-.22*r)*broad[...,None]
        isolated=np.maximum(broad,isolated)
    w=isolated[...,None]
    return clipc((1.-w)*base+w*fix)
def render(args,mode):
    return np.clip(args[2]+args[3]+delta(args,mode),0.,1.)
def spatial(*args):return render(args,'spatial')
def balanced(*args):return render(args,'balanced')
