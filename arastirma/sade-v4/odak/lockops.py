"""One common shift in the existing RGB box, optionally protecting the FP16-to-byte rounding."""
import numpy as np
from pathlib import Path
import runpy
rgb=runpy.run_path(str(Path(__file__).resolve().parent/'rgbprojection.py'))
bounds,protect=rgb['bounds'],rgb['protect']

def safety(q,d):
    lo,hi=bounds(q)
    z=(q+d)*255.
    cell=np.floor(z)
    k=cell+((z-cell)>=.5).astype(q.dtype)
    error=(np.clip(z,k-.4375,k+.4375)-z)/255.
    w=np.minimum(1.,4080.*np.max(abs(d),axis=-1,keepdims=True))
    return np.clip(d+w*error,lo,hi)
