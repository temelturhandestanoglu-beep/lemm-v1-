"""On-device feature ablation, paired dev diagnostics and gradient sanity."""
import json,torch
import numpy as np
from pathlib import Path
import gmnet as g,gmtrain as t,gmbank
from frontier import frozen

def paired(y,ref,group):
    a={r['name']:r for r in y['dev']['rows']}
    b={r['name']:r for r in ref['dev']['rows']}
    if set(a)!=set(b):raise ValueError('unpaired groups')
    rows=[]
    for name,u in a.items():
        if u['domain']!='light':continue
        va,vb=u['metrics'][group],b[name]['metrics'][group]
        if va['n']!=vb['n']:raise ValueError('support')
        rows.append(dict(family=name,n=va['n'],gain=None if not va['n'] else vb['value']-va['value']))
    enough=len(rows)>=8 and all(z['n']>=64 for z in rows)
    scores=np.array([r['gain'] for r in rows if r['gain'] is not None])
    if len(scores)==0:return dict(rows=rows,support=False)
    idx=np.random.default_rng(2027).integers(0,len(scores),size=(4000,len(scores)))
    ci=np.quantile(scores[idx].mean(1),[.025,.975])
    return dict(rows=rows,support=enough,mean=float(scores.mean()),ci=ci.tolist(),worst=float(scores.min()),
                independent=False)

def gradient(model,data,c):
    # Test a fixed batch and the same final clipped radiometric loss.
    sub={k:v[:1024] for k,v in data.items()}
    model=model.double()
    sub={k:v.double() for k,v in sub.items()}
    def objective():
        f,u=t.prepare(sub['f'],c)
        y=(f[...,:3]+model.delta(f,u)).clamp(0,1)
        return ((y-sub['t']).square()+1.e-6).sqrt().mean()
    log={}
    for module,layer in [('RGB',model.rgb.out),('DV',model.branch[0])]:
        p=layer.weight
        grad=torch.autograd.grad(objective(),p)[0]
        idx=np.unravel_index(int(grad.abs().argmax()),grad.shape)
        with torch.no_grad():
            value=p[idx].item()
            delta=1e-6
            p[idx]=value+delta
            plus=float(objective())
            p[idx]=value-delta
            minus=float(objective())
            p[idx]=value
        estimate=(plus-minus)/(2*delta)
        exact=grad[idx].item()
        log[module]=dict(auto=exact,central=estimate,error=abs(estimate-exact))
        if not abs(estimate-exact)<1e-6 or not abs(exact)>1e-10:raise ValueError('gradient')
        if module=='DV':
            log[module]['depth_norm']=float(grad[:,[12,13,14,15,19]].norm())
            log[module]['flow_norm']=float(grad[:,[16,17,18,20]].norm())
    return log

def audit(name,other):
    y=frozen(name)
    c=y['recipe']['args']
    model=g.load(g.HERE/'models'/f'{name}.lnr')
    dev=gmbank.bank('dev')
    if y['dev']!=t.evaluate(model,dev[0],c,dev[1]):raise ValueError('stale dev data')
    result={}
    for tag,bit,field in [('D',1,'edge'),('V',2,'object'),('DV',3,'all')]:
        # For D removal no support or depth-weighted distant term may survive.
        cfg=dict(c,flags=c['flags']&~(bit|4),radius=0 if bit&1 else c['radius'])
        fixed=dict(dev=t.evaluate(model,dev[0],cfg,dev[1]))
        z=frozen(other[tag])
        result[tag]=dict(fixed=paired(y,fixed,field),refitted=paired(y,z,field),
                         refit=z['model'],same_budget=z['recipe']['args']['steps']==c['steps'])
    log=gradient(model,gmbank.bank('train')[0],c)
    return dict(model=y['model'],gradient=log,comparisons=result)
