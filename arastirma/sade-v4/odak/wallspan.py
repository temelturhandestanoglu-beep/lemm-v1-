"""Derived, offline lower bounds, never a selectable rendering path."""
import sys
from pathlib import Path
import numpy as np
import wallcontrast as c
from summary import D,read,sha,write


def forced(e,open_mask):
    # Sum internal intervals once. Free ends have infimum zero.
    n,m,d=e.shape
    assert open_mask.shape==(n,m) and d==3 and e.dtype.kind=='i'
    closed=~open_mask
    given=np.zeros(m,np.int64)
    integer=given.copy()
    real=np.zeros(m,float)
    for i in range(n-1):
        active=closed[i].copy()
        for j in range(i+1,n):
            idx=active&closed[j]
            a=np.abs(e[j,idx]-e[i,idx])
            k=j-i
            q,r=np.divmod(a,k)
            v=((k-r)*q*q+r*(q+1)**2).sum(1)
            if k==1:given[idx]+=v
            integer[idx]+=v
            real[idx]+=(a*a).sum(1)/k
            active&=open_mask[j]
    return given,integer,real


def menu(e):
    # Dynamic programming keeps RGB together, chosen independently at each pixel.
    assert e.dtype.kind=='i'
    mae=np.abs(e).sum(-1).min(0).sum(0)
    cost=np.zeros((len(e),e.shape[2]),np.int64)
    for t in range(1,e.shape[1]):
        step=e[None,:,t]-e[:,None,t-1]
        cost=(cost[:,None,:]+(step*step).sum(-1)).min(0)
    return mae,cost.min(0)


def sources():
    return {**c.sources(),**{p:sha(D/p)for p in ('wallspan.py','test_wallspan.py','WALLSPAN-PLAN.md',
            'evidence/wallcontrast.json')}}


def analyse(key,xyz,ref,arms,prior):
    check=prior['records'][key]
    _,_,_,wall=c.old.planes(ref[-1],xyz)
    assert c.digest(ref[-1])==check['marker']
    assert all(c.digest(a)==check['sha'][name]for a,name in zip(arms,c.METHODS,strict=True))
    assert c.digest(ref[0])==check['sha']['V3'] and np.array_equal(arms[0],ref[4])
    assert not np.any(arms[:,1]!=arms[0,1]) and not np.any(arms[:,0,~wall]!=arms[0,0,~wall])
    delta=arms[:,0].astype(np.int64)-arms[:,1]
    e=delta[0]
    baseline=ref[0,0].astype(np.int64)-ref[0,1]
    fixed,integer,real=forced(e,wall)
    floor=(abs(e)*(~wall)[...,None]).sum((0,2))
    best_abs,best_step=menu(delta)
    abs_by=np.abs(delta).sum((1,3))
    sq_by=(np.diff(delta,axis=1)**2).sum((1,3))
    assert (fixed<=real).all() and (real<=integer+1.e-8).all() and (integer<=best_step).all()
    assert (floor<=best_abs).all() and (best_abs<=abs_by).all() and (best_step<=sq_by).all()
    v3m=np.abs(baseline).sum((0,2))
    v3s=(np.diff(baseline,axis=0)**2).sum((0,2))
    fixed_edge=(~wall[1:])&(~wall[:-1])
    costs=(np.diff(e,axis=0)**2).sum(-1)*fixed_edge
    np.testing.assert_array_equal(costs.sum(0),fixed)
    def point(i):
        return dict(xyz=xyz[i].tolist(),wall=wall[:,i].tolist(),plum=e[:,i].tolist(),v3=baseline[:,i].tolist(),
                    integer=int(integer[i]),control=int(v3s[i]),fixed=costs[:,i].tolist(),menu=int(best_step[i]))
    def count(row,ctrl):
        return dict(total=int(row.sum()),worse=int((row>ctrl).sum()),better=int((row<ctrl).sum()),
                    loss=int(np.maximum(row-ctrl,0).sum()),gain=int(np.maximum(ctrl-row,0).sum()))
    widths=1<<np.arange(6)
    masks=widths@wall
    n=len(xyz)
    shape=np.bincount(masks,minlength=64).tolist()
    step=dict(fixed=fixed,integer=integer,menu=best_step,V3=v3s,**dict(zip(c.METHODS,sq_by,strict=True)))
    trail=dict(fixed=floor,menu=best_abs,V3=v3m,**dict(zip(c.METHODS,abs_by,strict=True)))
    return dict(n=n,masks=shape,continuous=float(real.sum()),fixed_age=costs.sum(1).tolist(),
                step={k:count(y,v3s)for k,y in step.items()},trail={k:count(y,v3m)for k,y in trail.items()},
                never=int((masks==0).sum()),fixed_peak=point(int(fixed.argmax())),
                worst=point(int((integer-v3s).argmax())),menu_worst=point(int((best_step-v3s).argmax())))


def run(before,after):
    prior=read('wallcontrast')
    c.check_files(before,read('surface_orchard')['capture'])
    c.check_files(after,prior['capture'])
    results={}
    for net in c.NETS:
        new=c.unpack(np.fromfile(after/(net+'.bin'),np.uint8))
        for (case,ref),(case2,data)in zip(c.old.blocks(before/(net+'.bin')),new,strict=True):
            assert case==case2
            key=net+'/'+case
            row=results[key]=analyse(key,c.old.coordinates(case),ref,data,prior)
            print(key,*[row['step'][k]['total']for k in ('V3','plum','fixed','integer','menu')],
                  row['step']['integer']['worse'],row['trail']['fixed']['worse'])
    return dict(sources=sources(),results=results)


def verify(doc):
    old=read('wallcontrast')['records']
    assert doc['sources']==sources() and tuple(doc['results'])==tuple(old)
    for k,r in doc['results'].items():
        n=r['n']
        assert sum(r['masks'])==n==old[k]['n'] and r['never']==r['masks'][0]
        s,t=r['step'],r['trail']
        assert sum(r['fixed_age'])==s['fixed']['total']<=r['continuous']<=s['integer']['total']+1.e-7
        assert s['integer']['total']<=s['menu']['total']<=min(s[a]['total']for a in c.METHODS)
        assert t['fixed']['total']<=t['menu']['total']<=min(t[a]['total']for a in c.METHODS)
        for a in ('V3',*c.METHODS):
            means=old[k]['means'][a]
            assert round(means['temporal']**2*15*n)==s[a]['total']
            assert round(means['mae']*18*n)==t[a]['total']
        for group in (s,t):
            for v in group.values():
                assert v['total']==group['V3']['total']+v['loss']-v['gain']
                assert v['worse']+v['better']<=n and min(v.values())>=0
    return True


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==3:
        doc=run(*map(Path,sys.argv[1:]))
        assert verify(doc)
        write('wallspan',doc)
    elif len(sys.argv)>1:raise SystemExit('Use Orchard and contrast captures')
    assert verify(read('wallspan'))
