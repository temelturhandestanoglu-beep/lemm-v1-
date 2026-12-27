"""Colour-first projection into the unmodified per-channel correction bounds."""
import numpy as np

def bounds(q):
    cap=np.minimum(14./255.,np.minimum(q,1.-q))
    return -np.minimum(cap,np.maximum(q-.6/255.,0.)),np.minimum(cap,np.maximum(1.-q-.6/255.,0.))

def protect(q,d):
    # Optimise min_z min_t ||z - d - t 1||² over the original RGB box.
    # The three intervals are the feasible shifts for each individual channel.
    lo,hi=bounds(q)
    a,b=lo-d,hi-d
    left=a.max(-1,keepdims=True)
    right=b.min(-1,keepdims=True)
    nearest=np.minimum(np.maximum(0.,left),right)
    mid=.5*(left+right)
    # When the intervals do not overlap, two extremes are active.
    # The third interval either contains the midpoint or contributes the third bound.
    compromise=np.clip(mid,a,b).mean(-1,keepdims=True)
    offset=np.where(left<=right,nearest,compromise)
    return np.clip(d+offset,lo,hi)
