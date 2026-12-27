"""Development grid on archived line contacts, never an independent acceptance test."""
import sys, json
from pathlib import Path
import numpy as np
from gradtrain import stage,D

def data():
    z=[]; labels=[]; key=0
    for suite in stage.SUITES:
        for op in stage.d.q.MODELS:
            for phase in (0,1):
                t,_,shape=stage.replay(suite,op,phase)
                z.append(t)
                labels.extend(range(key,key+int(np.prod(shape[:-1]))))
                key=len(labels)
                labels[-int(np.prod(shape[:-1])):]=np.repeat(labels[-int(np.prod(shape[:-1])):],shape[-1])
    data=np.concatenate(z,axis=1)
    _,labels=np.unique(labels,return_inverse=True)
    assert len(np.unique(labels))==192
    # Intern identical triples without rounding any component.
    z,inv=np.unique(data[...,:3,:].reshape(-1,9),axis=0,return_inverse=True)
    return (*np.split(z,3,-1),inv.reshape(data.shape[:-2]),data[...,-1,:],labels)

def stats(v,ids):
    c=v[...,[0,2]]-v[...,1:2]
    raw=np.diff(c,axis=0)
    result=[]
    for u,labels in [(raw[:,:,1]-raw[:,:,2],ids),((raw[:,:,1:]-raw[:,:,:1]).reshape(12,-1,2),np.repeat(ids,2))]:
        e=(u*u).sum((0,2))
        result.append((np.max(abs(u),axis=-1),np.bincount(labels,weights=e)))
    return result

def differences(test,ref):
    return [int(n) for (a,e),(b,f) in zip(test,ref) for n in
            [((a>1+1.e-10)&(b<1.e-10)).sum(),(e>f+1.e-8).sum()]]

def grid():
    x,p,q,idx,v,ids=data()
    print(len(x),len(ids),flush=True)
    ref=stats(stage.rgb8(v),ids)
    a=p-x;b=q-p
    assert np.all((x@np.array([.25,.5,.25]))<=28/255.)
    curve=np.minimum(a*a/np.maximum(x,6/255.),.5*abs(a))
    err=a+.4*curve-b
    reach=np.minimum(np.minimum(q,1-q),14/255.)
    result=[]
    # Dynamic scale from the confidence in the two centre observations, no X chroma scaling.
    for j,limited in enumerate([np.clip(err,-1.5/255.,1.5/255.),err/(1.+127.5*abs(err)),np.clip(err,-3/255.,3/255.)]):
        for k in [.25,.375,.5,.625,.75,1.]:
            d=.275*a+k*limited
            mean=d.mean(-1,keepdims=True)
            z=a+b+d
            opponent=z-z.mean(-1,keepdims=True)
            for l in [0.,.125,.25,.3125,.375,.4375,.5]:
                for m in [0.,.5,1.]:
                    # Counterfactual only. Check lost colour independently before applying any estimate.
                    u=d-l*opponent-m*mean
                    room=np.maximum(0.,np.where(u>0.,1.-q,q)-.60/255.)
                    y=q+np.sign(u)*np.minimum(abs(u),np.minimum(room,reach))
                    counts=differences(stats(stage.rgb8(y)[idx],ids),ref)
                    result.append([j,k,l,m,*counts])
    return result

if __name__=='__main__':
    rows=grid()
    print(sorted(rows,key=lambda z:sum(z[4:]))[:12])
    (D/'evidence/grid.json').write_text(json.dumps(dict(columns=['variant','residual','opponent','common','hue_new','hue_worse','empty_new','empty_worse'],rows=rows),allow_nan=False)+'\n')
