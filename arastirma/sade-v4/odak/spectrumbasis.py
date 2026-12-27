"""Bounded per-channel exposure and a separate achromatic curvature subspace."""
from pathlib import Path
import runpy
import numpy as np

old=runpy.run_path(str(Path(__file__).with_name('bandbasis.py')))
CORE=(0,6,8,10,12,14,16,18,19,20)
SHARED=(1,2,3,4,5,7,9,11,13,15,17,21)
assert sorted(CORE+SHARED)==list(range(22))

def mean(a):
    return a.mean(axis=-1,keepdims=True)

def signals(x,p,q):
    s,t=q-x,(q-p)-(p-x)
    bank=old['signals'](x,s,t)
    dark=s/(x+q+6./255.)
    high=s/((1.-x)+(1.-q)+6./255.)
    # Even, odd and cross-channel response at both ends of the signal range.
    return ([bank[i] for i in CORE]+[s*dark,abs(s)*dark,s*high,abs(s)*high,
                                     mean(s)*dark,mean(s)*high],
             [bank[i] for i in SHARED])

def matrix(x,p,q):
    vectors,common=signals(x,p,q)
    def grey(a):return np.broadcast_to(mean(a),a.shape)
    return np.stack([u for v in vectors for u in (v,grey(v))]+[grey(v) for v in common],-1)

def predict(pair,w):
    vectors,common=pair
    # Do not expand the coefficient matrix for long sequences.
    total=sum(w[2*i]*v for i,v in enumerate(vectors))
    level=sum(w[2*i+1]*mean(v) for i,v in enumerate(vectors))
    if len(w)==44:
        level+=sum(c*mean(v) for c,v in zip(w[32:],common,strict=True))
    else:assert len(w)==32
    return total+level
