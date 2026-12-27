"""Learn a continuous signed tone curve, using only the 96 phase-zero crops.

The two corrections share the input RGB. There are no neighbour or style inputs.
The signal is exactly zero when both measured increments are zero.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

D = Path(__file__).resolve().parent
STYLES = ('standard', 'natural', 'cinematic')
GROUPS = ('signed','curve','bright','curve_bright','absolute','curve_abs','density','shoulder',
          'cone','curvature','cone_abs','chroma','relative','relative_abs','pale','toe')


def signals(x,p,q):
    s = q-x
    t = (q-p)-(p-x)
    lum = x@np.array([.25,.50,.25],dtype=x.dtype)
    lum = lum[...,None]
    peak = np.max(abs(s),axis=-1,keepdims=True)
    day = np.clip((lum-24./255.)*(255./48.),0.,1.)
    day = day*day*(3.-2.*day)
    cone = np.clip((x-lum)*4.,-1.,1.)
    gain = 1./(lum+.125)
    relative = s*gain
    yield s
    yield t
    yield s*day
    yield t*day
    yield abs(s)
    yield abs(t)
    yield s*(peak/(peak+12./255.))
    yield s*np.maximum(0.,1.-(8./255.)/np.maximum(peak,1.e-6))
    yield s*cone
    yield s*np.clip(relative,-1.,1.)
    yield abs(s)*cone
    yield peak*cone
    yield .25*relative
    yield .25*abs(relative)
    yield s*lum
    yield t*(.25*gain)


def features(x,p,q):
    for signal in signals(x,p,q):
        yield signal
        yield np.broadcast_to(signal.mean(-1,keepdims=True),signal.shape)


def train(folder):
    sys.path[:0] = [str(D.parent/'omuz'),str(D.parent/'koruma')]
    from still import st, sub
    n = 2*len(GROUPS)+4
    out = np.zeros((3,3,n,n))
    for i,style in enumerate(STYLES):
        x,p,q,n1,n3 = [sub(a,0) for a in st.read(folder,style)]
        assert x.shape==(32,108,108,3)
        for j in range(0,32,4):
            r = slice(j,j+4)
            z = np.stack([*features(x[r],p[r],q[r]),(n1-q)[r],(n3-q)[r],(x-q)[r],(p-q)[r]],-1)*255.
            color = z[...,[0,2],:]-z[...,1:2,:]
            diffs = np.concatenate([np.diff(z,axis=ax).reshape(-1,n) for ax in (1,2)])
            for k,v in enumerate((z,color,diffs)):
                a = v.reshape(-1,n)
                out[i,k] += (a.T@a)/len(a)/8.
        print(style,'completed',flush=True)
    return out


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    matrices = train(Path(sys.argv[1]))
    files = [Path(__file__).resolve(),D.parent/'omuz/still.py',D.parent/'koruma/settled.py',D.parent/'koruma/pins.json']
    m = np.array(json.loads((D/'evidence/jointmoments.json').read_text())['matrix'])
    idx = [*range(8),14,15,-4,-3,-2,-1]
    take = [*range(10),-4,-3,-2,-1]
    for k in (0,2):
        np.testing.assert_allclose(matrices[:,k].mean(0)[np.ix_(idx,idx)],m[k][np.ix_(take,take)],rtol=0,atol=1e-10)
    (D/'evidence/tonalmoments.json').write_text(json.dumps(dict(matrices=matrices.tolist(),styles=STYLES,
        inputs={str(p.relative_to(D.parent)):digest(p) for p in files},groups=GROUPS,tiles=96,phase=0),
        allow_nan=False,indent=1)+'\n')
