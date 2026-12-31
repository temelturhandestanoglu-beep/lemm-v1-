"""Independent opening labels are never supplied to the model."""
from pathlib import Path
import gzip,json
import numpy as np
import gmnet,gmbank
from game.proof import codes,floats
from measure.inputs import previous
from field import probe
import train

def confusion(ready,hidden,positive,observed):
    tp=int((positive&ready&hidden).sum())
    tn=int((~positive&ready&~hidden).sum())
    fp=int((positive&ready&~hidden).sum())
    fn=int((~positive&ready&hidden).sum())
    return dict(tp=tp,tn=tn,fp=fp,fn=fn,observable=int((ready&observed).sum()),support=int(ready.sum()))

def rates(c):
    t,n,p,f=(c[k] for k in ('tp','tn','fp','fn'))
    ratio=lambda a,b:float(a/b) if b else None
    return dict(precision=ratio(t,t+p),recall=ratio(t,t+f),false_accept=ratio(f,t+f),
                false_reject=ratio(p,n+p),coverage=ratio(c['observable'],c['support']))

def combine(rows):
    keys=rows[0]
    return {k:sum(r[k] for r in rows) for k in keys}

def evaluate(d,geom):
    depth,v,prev,z=geom
    valid=~d['hud']&~d['cut'][:,None,None]
    reachable=valid&d['valid']
    mixed=d['mixed']&reachable
    hidden=d['occluded']&reachable
    moving=np.linalg.norm(d['mv'],axis=-1)>.05
    masks={'all':reachable,'mixed':mixed,'interior':reachable&~mixed,
           'static':reachable&~moving,'motion':reachable&moving}
    groups=dict(subject=int(valid.sum()),uncovered=int(hidden.sum()),
                still_uncovered=int((hidden&~moving).sum()),occluded_prev=int(hidden.sum()),
                mixed=int(mixed.sum()),visible=int((reachable&~hidden&~mixed).sum()),
                outside=int((valid&~d['valid']).sum()),cut=int(d['cut'].sum()),
                unknown=int((reachable&~np.isfinite(v).all(-1)).sum()))
    finite=np.isfinite(v).all(-1)&np.isfinite(z)&(z>0)
    seen=support=block=0
    for _,_,s,total,q in gmnet.footprint(v,prev,z):
        seen=seen+s
        block=block+q
        support=support+total
    # A separate slope compensation control is evaluated on open dev only.
    slope=0.
    for a,b in ((1,0),(0,1)):
        slope=slope+np.minimum(abs(gmnet.shift(z,a,b)-z),abs(gmnet.shift(z,-a,-b)-z))
    tol=.0075*z+1.e-5+np.nan_to_num(slope,nan=0.).clip(0,.025*np.nan_to_num(z))
    slope_block=0.
    for r,c,_,w,_ in gmnet.footprint(v,prev,z):
        old=prev[np.arange(len(v))[:,None,None],r,c]
        slope_block=slope_block+w*(old<z-tol)
    tests={'direct':block>.5,'slope_control':slope_block>.5,'unsafe_depth':sum(q for *_,q in gmnet.footprint(v,prev,depth))>.5}
    data={label:{k:confusion(m,hidden,pred,finite&(support>.5)) for k,m in masks.items()} for label,pred in tests.items()}
    return dict(groups=groups,tests=data)

def report(rows):
    output={}
    for domain in sorted({r['domain'] for r in rows}):
        subset=[r for r in rows if r['domain']==domain]
        output[domain]={}
        for k,groups in subset[0]['tests'].items():
            output[domain][k]={}
            for name in groups:
                table=combine([r['tests'][k][name] for r in subset])
                r=rates(table)
                output[domain][k][name]=dict(counts=table,rates=r,passed=all(
                    v is not None and (v<=.05 if a.startswith('false') else v>=.95) for a,v in r.items()))
    return output

def run():
    rows=[]
    for kind,name,d,geo in gmbank.timeline('dev'):
        a=geo()
        twin=geo(True)
        if kind=='field':
            static=geo(False,True)
            if not np.allclose(twin[1],static[1],equal_nan=True):raise ValueError('field camera')
            if not np.allclose(twin[0][~d['obj']],a[0][~d['obj']],atol=1e-4):raise ValueError('wrong field height')
            if not np.all(a[0][d['obj']]==71):raise ValueError('plate')
        rows.append(dict(domain=kind,family=name,**evaluate(d,a)))
    return dict(split='dev',rows=rows,summary=report(rows))
if __name__=='__main__':
    out=run()
    train.record(gmnet.WORK/'visibility.json',out)
    for k,v in out['summary'].items():print(k,v['direct']['all'],flush=True)
