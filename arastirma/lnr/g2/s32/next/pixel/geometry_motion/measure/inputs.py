"""Geometry adapter for full, uncut sequences from ray2 and Light32."""
import numpy as np


def previous(a):
    return np.concatenate((a[:1], a[:-1]),axis=0)


def geometry(d, twin=False, camera=False):
    """Return D, V, previous depth, expected previous camera Z. NaN = unavailable.

    A separate camera-only control intentionally treats all scene points as static.
    Dynamic motion uses the producer's backward vectors. No perfect visibility or
    identity/mixed-surface labels enter this calculation.
    """
    suffix = "0" if twin else ""
    depth = np.array(d["depth"+suffix],dtype="f",copy=True)
    n,h,w = depth.shape
    if ("camera" in d) == ("pose" in d) or n == 0:
        raise ValueError("expected exactly one supported camera producer")
    invalid = (~np.isfinite(depth)) | (depth<=0) | np.asarray(d["hud"],bool)
    depth[invalid] = np.nan
    cut = np.asarray(d["cut"],bool) | np.asarray(d.get("reset",False),bool)
    cut[0] = True
    prev = previous(depth)
    prev[cut] = np.nan
    v,u = np.indices((h,w),dtype="d")
    v -= (h-1)/2
    u -= (w-1)/2
    if not camera:
        mv = np.array(d["mv"+suffix],dtype="f",copy=True)
    if "camera" in d:
        # Light32 rays: origin=120*eye + (tx+c*u,ty+v,-s*u), direction=-eye.
        # Occluder translates only along world X, so world Z is conserved.
        theta,tx,ty = np.asarray(d["camera"],dtype="d").T[:,:,None,None]
        c,s = np.cos(theta),np.sin(theta)
        z = (120.-depth)*c-u*s
        if camera:
            x = tx+u*c+(120.-depth)*s
            px = (x-previous(tx))*previous(c) - z*previous(s)
            py = v+ty-previous(ty)
            mv = np.stack((px-u,py-v),-1).astype("f")
        expected = (120.-(z+(u+mv[...,0])*previous(s))/previous(c)).astype("f")
    else:
        # ray2 is an in-plane camera over a dimensionless height chart.
        # Mapped material points retain height (discrete atlas interpolation
        # can disagree at seams). This is not a depth in physical metres.
        expected = depth.copy()
        if camera:
            c,s,t = np.asarray(d["pose"],dtype="d").T[:,:,None,None]
            x,y = c*u-s*v+t-previous(t),s*u+c*v
            px = previous(c)*x+previous(s)*y
            py = -previous(s)*x+previous(c)*y
            mv = np.stack((px-u,py-v),-1).astype("f")
    qx,qy = u+mv[...,0],v+mv[...,1]
    ok = ((np.abs(qx)<=(w-1)/2) & (np.abs(qy)<=(h-1)/2)
          & ~cut[:,None,None] & ~invalid & np.isfinite(mv).all(-1))
    mv[~ok] = np.nan
    expected[~ok | ~np.isfinite(expected) | (expected<=0)] = np.nan
    return depth,mv,prev,expected
