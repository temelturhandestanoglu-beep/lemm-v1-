"""Causal two-frame selector. The second reconstruction is diagnostic only."""
import numpy as np


def disocclusion(raw, flow, z):
    # Coordinates in previous frame, nearest pixel for the controlled experiment.
    if z is None or z.shape != raw.shape[:3] or flow.shape != (*z.shape, 2):
        raise ValueError("matching linearized near-to-far guides required")
    T, h, w = z.shape
    y, x = np.indices((h, w))
    age = np.zeros_like(z, dtype=np.uint8)
    for t in range(1, T):
        f = flow[t]
        ok = np.isfinite(f).all(2) & (np.abs(f) < max(w,h)).all(2)
        dx,dy = np.rint(np.where(ok[:,:,None],f,0)).astype(np.int32).transpose(2,0,1)
        qx, qy = x+dx, y+dy
        ok &= (qx>=0)&(qx<w)&(qy>=0)&(qy<h)
        qx,qy = qx.clip(0,w-1), qy.clip(0,h-1)
        p, c = z[t-1,qy,qx], z[t]
        ok &= (p>=0)&(p<=1)&(c>=0)&(c<=1)
        change = np.abs(raw[t].astype(np.int16) - raw[t-1,qy,qx]).max(-1)
        same = ok & (np.abs(c-p)<.015) & (change<=14)
        if same.sum() < h*w*.55:
            continue
        # Do not qualify moving foreground, untrusted motion or a global flash.
        newly = ok & (c>p+.025) & (change>=32)
        a = np.full((h,w),-1,dtype=np.int32)
        a[qy[same],qx[same]] = y[same]*w+x[same]
        witness = a[qy,qx]
        rel = f.reshape(-1,2)[witness.clip(min=0)]-f
        newly &= (witness>=0)&(np.abs(rel).max(-1)>=1.)
        age[t,newly] = 1
        kept = same & (age[t-1,qy,qx]==1)
        age[t,kept] = 2
    return age


def switch(raw,v3,other,flow,z):
    """Combine two independent *recorded* streams, never feed the result back."""
    age = disocclusion(raw,flow,z)
    return np.where(age[...,None]!=0,other,v3), age

