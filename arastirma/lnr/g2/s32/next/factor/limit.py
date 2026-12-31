"""Lower bounds for two frozen experts. Only the old ray2 FP32 regression data."""
from pathlib import Path
import sys
import numpy as np
import torch
from benefit import base,measure
from factor.cause42 import decompose
from identity import sha
import radiance as r,fit2

def lower(a,b,t):
    """Minimize mean abs(clip(a+u*(b-a))-t), once per pixel and once per group."""
    if a.shape!=b.shape or a.shape!=t.shape or a.ndim!=2 or a.shape[1]!=3 or not len(a):
        raise ValueError('nonempty RGB rows required')
    a,b,t=(np.asarray(q,dtype=np.float64) for q in (a,b,t))
    if not np.isfinite([a,b,t]).all() or t.min()<0 or t.max()>1:raise ValueError('range')
    v=b-a
    size=t.size
    def error(u):return np.abs((a+v*u).clip(0.,1.)-t).mean(-1)
    start=error(0.)
    best=np.minimum(start,error(1.))
    # Between knots the derivative is constant. Start at minus infinity,
    # where every non-constant term is clipped. Slope jumps are -1,+2,-1
    # times |v|, independent of traversal direction, including T=0 or T=1.
    points=[]
    jumps=[]
    for goal,weight in [(0.,-1.),(t,2.),(1.,-1.)]:
        u=np.divide(goal-a,v,out=np.zeros_like(v),where=v!=0)
        for x in u.T:
            best=np.minimum(best,error(x.clip(0.,1.)[:,None]))
        points.append(u.ravel().clip(0.,1.))
        jumps.append(abs(v.ravel())*weight/size)
    points=np.concatenate([*points,[0.,1.]])
    changes=np.concatenate([*jumps,[0.,0.]])
    index=points.argsort(kind='stable')
    knots=points[index]
    slopes=changes[index].cumsum()
    costs=start.mean()+np.r_[0.,(np.diff(knots)*slopes[:-1]).cumsum()]
    u=float(knots[costs.argmin()])
    value=float(error(u).mean())
    if abs(value-costs.min())>1e-9 or value<best.mean()-1e-9:raise ArithmeticError('envelope')
    return dict(n=len(t),pixel=float(best.mean()),frame=value,gate=u)

@torch.no_grad()
def study():
    torch.set_num_threads(1)
    p=r.HERE/'models/r42.lnr'
    m=r.load(p)
    d=base.load(r.HERE/'benefit/r42.json.gz')
    ref=d['sets']['ray2_fp32']['rows']
    if sha(p)!=d['model']:raise ValueError('model')
    records={}
    for path in base.legacy('ray2')[0]:
        data=fit2.npz(path)
        scene=measure.Scene(data,'fp32')
        x,f,w=decompose(m,scene.x)
        a,b=[part.predict(f)[2] for part in (m.film,m.direct)]
        native=(x+(a+w*(b-a))).clamp(0,1).numpy()
        lo,hi=(x+a).numpy(),(x+b).numpy()
        t=data['t']
        rows={}
        for group in ('mat4','mat5'):
            mask=scene.groups[group]
            results=[]
            for i,sel in enumerate(mask):
                if sel.any():
                    results.append(dict(index=i,**lower(lo[i][sel],hi[i][sel],t[i][sel])))
            old=ref[path.stem]
            n=int(mask.sum())
            original=float(np.abs(native[mask]-t[mask]).mean(dtype='d'))
            if n<64 or n!=old['Y']['n'][group] or abs(original-old['Y']['values'][group])>1e-7:
                raise ValueError('group')
            entry={key:sum(f[key]*f['n'] for f in results)/n for key in ('pixel','frame')}
            if entry['frame']>original+1e-6:raise ValueError('unreachable native')
            rows[group]=dict(**entry,n=n,frames=results,r42=original,s32=old['S32']['values'][group])
        records[path.stem]=dict(scene=sha(path),**rows)
    summary={group:{key:float(np.mean([v[group][key] for v in records.values()]))
                    for key in ('pixel','frame','r42','s32')} for group in ('mat4','mat5')}
    print(summary)
    return dict(model=sha(p),source=sha(__file__),regression_only=True,uses_target=True,
                precision='FP32 inputs and endpoints, float64 interpolation',summary=summary,rows=records)

if __name__=='__main__':base.save(Path(sys.argv[1]),study())
