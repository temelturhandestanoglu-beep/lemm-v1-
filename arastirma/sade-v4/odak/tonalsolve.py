"""Select a centre-only RGB basis with simultaneous colour and strength restrictions."""
from pathlib import Path
import json

import numpy as np
from scipy.optimize import minimize

from tonaltrain import D, GROUPS, STYLES, digest


def rms(m, w):
    def measure(k, i):
        v = np.r_[w,np.zeros(4)]
        if i is not None:v[i] = -1.
        return np.sqrt(v@m[k]@v)
    return np.array([measure(0,i) for i in (-4,-3,-2,None)]+[measure(1,-3),measure(2,-3)])


def solve(matrices, groups, *, joint=False, color=.3, edge=.2, reg=.1, levels=(7.39,14.08,2.04)):
    idx = np.array([2*i+j for i in groups for j in range(2)])
    n = len(idx)
    g = matrices.mean(0)
    targets = np.eye(g.shape[-1])[-4:]
    def quadratic(mat,t):
        b = mat[idx]@t
        a = mat[np.ix_(idx,idx)]
        c = t@mat@t
        return lambda w:w@a@w-2*b@w+c,lambda w:2*(a@w-b)
    h = g[0]+color*g[1]+edge*g[2]
    h[idx,idx] += reg
    value,grad = quadratic(h,targets[1])
    checks = []
    def add(mat,lims):
        for ref,sign,goal in zip([targets[0],targets[2],np.zeros_like(targets[0])],[-1.,1.,1.],lims,strict=True):
            r,j = quadratic(mat,ref)
            checks.append(dict(type='ineq',fun=lambda w,r=r,l=goal,s=sign:s*(r(w)-l*l),
                               jac=lambda w,j=j,s=sign:s*j(w)))
    add(g[0],levels)
    if joint:
        for mat,limits in zip(matrices,[(7.58,13.92,1.88),(7.74,14.23,2.),(7.03,13.87,1.78)],strict=True):
            add(mat[0],limits)
    seeds = [np.eye(n)[0]*.16,np.linalg.solve(h[np.ix_(idx,idx)],h[idx,-3])]
    seeds.append(np.linalg.solve((h+g[0])[np.ix_(idx,idx)],h[idx,-3]+g[0,idx,-4]))
    attempts = []
    for seed in seeds:
        r = minimize(lambda w:value(w)/100.,seed,method='SLSQP',jac=lambda w:grad(w)/100.,
                     constraints=checks,options={'maxiter':350,'ftol':1e-10})
        err = min(c['fun'](r.x) for c in checks)
        attempts.append(dict(status=int(r.status),margin=float(err)))
        if r.success and err>=-1e-8:
            full = np.zeros(len(GROUPS)*2)
            full[idx] = r.x
            return full,attempts
    return None,attempts


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    src = D/'evidence/tonalmoments.json'
    record = json.loads(src.read_text())
    assert list(GROUPS)==record['groups'] and record['tiles']==96 and record['phase']==0
    m = np.array(record['matrices'])
    runs = {}
    for n,groups in [('all',list(range(16))),('signed',list(range(8))),
                     ('exposure',[0,1,4,5,6,8,9,10,12,13,14,15]),
                     ('contract',[0,4,6,8,9,10,11,12,13,14]),('phase',[0,4,6,9,12,13,14])]:
        for joint in (False,True):
            key = n+('-styles' if joint else '')
            w,attempts = solve(m,groups,joint=joint)
            result = runs[key] = dict(attempts=attempts,groups=groups,joint=joint)
            if w is None:
                print(key,'infeasible search')
                continue
            result.update(weights=w.tolist(),rms=rms(m.mean(0),w).tolist(),styles=[rms(v,w).tolist() for v in m])
            print(key,np.round(result['rms'],5),np.round(abs(w.reshape(-1,2)).max(1),2))
    (D/'evidence/tonalstudy.json').write_text(json.dumps(dict(runs=runs,inputs={str(p.relative_to(D)):digest(p)
        for p in (Path(__file__).resolve(),src)}),allow_nan=False,indent=1)+'\n')
