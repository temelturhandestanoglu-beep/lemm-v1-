"""Best possible pre-limit fit in a specified linear feature span on phase zero only."""
import json
from pathlib import Path
import numpy as np
from frontier import solve, SIGNS
from tonaltrain import D, GROUPS, digest


def projection(block,indices,limits):
    # Column targets are N3-Q, N1-Q, X-Q, 0. All Gram matrices use code^2 units.
    y = [-3,-4,-2]
    t = np.zeros((4,4))
    f = block[np.ix_(indices,indices)]
    b = np.zeros((len(indices),4))
    b[:,:3] = block[np.ix_(indices,y)]
    t[:3,:3] = block[np.ix_(y,y)]
    assert np.linalg.eigvalsh(f).min()>1e-9
    basis = np.linalg.solve(f,b)
    h = b.T@basis
    off = np.diag(t-h)
    assert off.min()>-1e-8
    a = np.eye(4)[:,1:]-np.eye(4)[:,:1]
    g = a.T@h@a
    r = np.square(limits)-off[1:]
    optimum = solve(g,r,(0,1,2))
    z = np.array(optimum['multipliers'])*SIGNS
    weights = basis@np.r_[1.,z]/(1.+z.sum())
    e = weights@f@weights - 2.*weights@b + np.diag(t)
    slack = SIGNS*(np.square(limits)-e[1:])
    lb = off[0]+optimum['lower_squared']
    # Independent Lagrangian minimum in the original basis, without the projections.
    k = 1.+z.sum()
    v = b@np.r_[1.,z]
    raw = t[0,0]+z@(np.diag(t)[1:]-np.square(limits))-v@np.linalg.solve(k*f,v)
    assert k>0 and slack.min()>-1e-8 and abs(lb-raw)<1e-8 and abs(lb-e[0])<1e-8
    return dict(N3=float(np.sqrt(e[0])),rms=np.sqrt(e).tolist(),limits=list(limits),
                unconstrained=float(np.sqrt(off[0])),active=optimum['active'],dual=raw,
                dual_gap=float(e[0]-raw),multipliers=optimum['multipliers'],
                condition=float(np.linalg.cond(f)),indices=indices,weights=weights.tolist())


def experiment():
    src = D/'evidence/tonalmoments.json'
    record = json.loads(src.read_text())
    assert record['phase']==0 and record['tiles']==96 and record['groups']==list(GROUPS)
    for p,d in record['inputs'].items():assert digest(D.parent/p)==d
    m = np.array(record['matrices'])[:,0].mean(0)
    g = list(range(32))
    limits = dict(joint=(7.46,14.03,1.94),guard=(7.39,14.08,2.04))
    spaces = dict(eight=g[:8],expanded=g,total_only=[2*i+j for i in (0,2,4,6,7,8,9,10,11,12,13,14) for j in (0,1)])
    out = {}
    for name,ids in spaces.items():
        out[name] = {}
        for test,values in limits.items():
            row = out[name][test] = projection(m,ids,values)
            print(name,test,row['active'],np.round(row['rms'],6))
    files = (Path(__file__).resolve(),src,D/'frontier.py')
    return dict(inputs={str(p.relative_to(D)):digest(p)for p in files},phase=0,tiles=96,results=out)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    (D/'evidence/tonalbound.json').write_text(json.dumps(experiment(),allow_nan=False,indent=1)+'\n')
