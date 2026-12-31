"""Factorial intervention on previously opened twins. No model or threshold fitting."""
import argparse
from pathlib import Path
import numpy as np
import torch
import radiance as r
from projection import features
from benefit import base,measure as q
import fit2, measure2 as metrics
from identity import sha

KEYS=tuple(k+a for a in q.AGES for k in ('ghost','reverse'))
CASES=('native','meter_X','meter_X0','support_X','support_X0','both_X','both_X0')

def decompose(m,x):
    v=r.tensor(x)
    f=features(v).permute(0,2,3,1)
    return v.permute(0,2,3,1),f,m.weight(v)[:,None,None,:]

def predict(m,part,*,support=None,meter=None):
    x,f,w=part
    if support is not None:
        f=torch.cat([f[...,:24],support[1][...,24:]],-1)
    if meter is not None:w=meter[2]
    a=m.direct.predict(f)[2]
    b=m.film.predict(f)[2]
    return (x+(b+(a-b)*w)).clamp(0,1).contiguous().numpy()

def trace(d,y,y0):
    values={}
    metrics._traces(values,d.d,y,y0,d.age,d.old)
    return {k:{'n':values[k+'_n'],'value':values[k],'area':values[k+'_area'],
               'p95':values[k+'_p95']} for k in KEYS}

def summary(rows):
    out={}
    for case in CASES:
        out[case]={}
        for k in KEYS:
            take={name:v['results'][case][k]['value'] for name,v in rows.items()
                  if v['results'][case][k]['n']>=64}
            out[case][k]=dict(n=len(take),mean=float(np.mean(list(take.values()))) if take else None,
                              worst=max(take,key=take.get) if take else None,
                              maximum=max(take.values(),default=None))
    return out

def verify(native,reference):
    for k in KEYS:
        a=native[k]
        b=reference['values'][k]
        if a['n']!=reference['n'][k] or (a['value'] is None)!=(b is None) or (
                b is not None and abs(a['value']-b)>1e-7):
            raise ValueError('incompatible R42 evidence '+k)

@torch.no_grad()
def measure(m,d,mode,ref):
    parts=[decompose(m,a) for a in (d.x,d.x0)]
    y,y0=[q.code(predict(m,p),mode) for p in parts]
    native=trace(d,y,y0)
    verify(native,ref)
    res=dict(native=native)
    for suffix,p in zip(('X','X0'),parts):
        for key,change in [('meter',dict(meter=p)),('support',dict(support=p)),
                           ('both',dict(meter=p,support=p))]:
            a,b=[q.code(predict(m,v,**change),mode) for v in parts]
            res[key+'_'+suffix]=trace(d,a,b)
    da=(parts[0][2]-parts[1][2]).abs()
    db=(parts[0][1][...,24:]-parts[1][1][...,24:]).abs()
    return dict(results=res,gate_max=float(da.max()),gate_mean=float(da.mean()),
                support_max=float(db.max()),support_mean=float(db.mean()))

def run(path):
    torch.set_num_threads(1)
    weights=r.HERE/'models/r42.lnr'
    frozen=r.HERE/'benefit/r42.json.gz'
    ref=base.load(frozen)
    m=r.load(weights)
    if sha(weights)!=ref['model'] or any(p.a.weight[:,6:].count_nonzero() for p in (m.direct,m.film)):
        raise ValueError('requires R42 point experts')
    tables={}
    for domain in base.DOMAINS:
        paths=base.legacy(domain)[0]
        for mode in q.MODES:
            name=domain+'_'+mode
            rows={}
            for p in paths:
                d=q.Scene(fit2.npz(p),mode)
                key=p.stem
                rows[key]=dict(scene=sha(p),**measure(m,d,mode,ref['sets'][name]['rows'][key]['Y']))
            tables[name]=dict(rows=rows,summary=summary(rows))
            print(name,flush=True)
            for k,v in tables[name]['summary'].items():
                print(k,*[round(v[j]['mean'],7) for j in KEYS],flush=True)
    base.save(path,dict(model=sha(weights),base=sha(frozen),source=sha(__file__),
                        regression_only=True,uses_counterfactual=True,sets=tables))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    run(p.parse_args().out)
