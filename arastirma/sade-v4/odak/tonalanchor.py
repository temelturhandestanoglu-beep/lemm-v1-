"""Fix a low-light response and solve the remaining constrained subspace from the 96 crops."""
import json
import sys
from pathlib import Path
import numpy as np
from tonaltrain import D,digest
from tonalfit import data, GOAL, SIGN, stats
from tonalbound import solve, SIGNS
from echomodel import limit


def gate(x,s,mode):
    lum = x@np.array([.25,.5,.25],dtype=x.dtype)
    if mode=='value':
        u = (lum-24./255.)*(255./48.)
    elif mode=='edit':
        u = np.max(abs(s),axis=-1)*(255./16.)
    else:
        raise ValueError(mode)
    u = np.clip(u,0.,1.)[...,None]
    return u*u*(3.-2.*u)


def anchored(mat,out,base,mode):
    x,q,one,three = out
    z = mat*gate(x.reshape(-1,3),(q-x).reshape(-1,3),mode).repeat(3,axis=-1).reshape(-1,1)
    targets = np.stack((three-q-base,one-q-base,x-q-base,-base),axis=-1)
    h = (255.**2/len(z))
    gram = (z.T@z)*h
    b = (z.T@targets)*h
    c = (targets.T@targets)*h
    # Edit-mode includes a possible exact or near linear dependence. Record all singular values.
    eigen,U = np.linalg.eigh(gram)
    assert eigen.min()>1.e-9
    basis = np.linalg.solve(gram,b)
    proj = b.T@basis
    residual = np.diag(c-proj)
    assert residual.min()>-1.e-9
    a = np.eye(4)[:,1:]-np.eye(4)[:,:1]
    g = a.T@proj@a
    levels = GOAL.copy()
    attempts = []
    for _ in range(6):
        opt = solve(g,np.square(levels)-residual[1:],(0,1,2))
        multipliers = np.array(opt['multipliers'])*SIGNS
        u = np.r_[1.,multipliers]
        w = basis@u/u.sum()
        unrestricted = residual[0]+opt['lower_squared']
        assert abs(w@gram@w-2.*w@b[:,0]+c[0,0]-unrestricted)<1.e-8
        w = np.rint(w*8192.)/8192.
        d = base+z@w
        raw = stats(q+d,*out)
        final = stats(q+limit(q,d),*out)
        slack = np.minimum(SIGN*raw[:3],SIGN*final[:3])-SIGN*GOAL
        ok = bool((slack>=0.).all())
        attempts.append(dict(levels=levels.tolist(),raw=raw.tolist(),final=final.tolist(),passed=ok,
                             lower_rms=float(np.sqrt(unrestricted)),weights=w.tolist()))
        if ok:break
        levels += SIGN*np.where(slack<0.,-slack+.002,0.)
    return dict(eigen=eigen.tolist(),attempts=attempts)


def run(folder):
    src = D/'evidence/jointweights.json'
    original = json.loads(src.read_text())['weights']['relief']['weights']
    mat,out = data(folder)
    v = np.zeros(32)
    # Relief S, T, day*S, day*T, H, day*H. The last term is formed separately.
    v[:8] = original[:8]
    v[14:16] = original[8:10]
    x,q,_,_ = out
    day = gate(x.reshape(-1,3),(q-x).reshape(-1,3),'value').repeat(3,axis=-1).ravel()
    base = mat@v+day*(mat[:,14:16]@original[10:12])
    runs = {}
    for mode in ('value','edit'):
        rec = runs[mode] = anchored(mat,out,base,mode)
        r = rec['attempts'][-1]
        print(mode,len(rec['attempts']),r['passed'],np.round(r['final'],6),flush=True)
    files = [Path(__file__).resolve(),src,D/'tonalfit.py',D/'tonaltrain.py',D/'frontier.py',D/'echomodel.py']
    return dict(phase=0,tiles=96,order=['N1','X','Q','N3'],requirements=GOAL.tolist(),
                inputs={str(p.relative_to(D)):digest(p) for p in files},runs=runs)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    record = run(Path(sys.argv[1]))
    (D/'evidence/tonalanchor.json').write_text(json.dumps(record,allow_nan=False,indent=1)+'\n')
