"""Isolate the legacy innovation term. No new scores on the held-out banks."""
import json,sys,hashlib
from pathlib import Path
import numpy as np
import blind
import residualmodel as r
D=Path(__file__).resolve().parent
E=D/'evidence'

def estimates(x,p,q,own,slot):
    a,b=p-x,q-p
    u=np.where(slot,b,a)-own
    m=np.where(slot,b-a,a-b)
    d=r.settled(x,p,q)
    h=m*r.norm(u)/(r.norm(u)+1./255.**2)
    s=np.where(slot,1.0078125,1.6328125)
    k=np.where(slot,-.078125,-.0859375)
    # First replace one term at a time. Then force the update to vanish if
    # B agrees with the local response A + A² / max(X,6/255).
    curv=np.minimum(a*a/np.maximum(x,6./255.),.5*abs(a))
    err=np.where(slot,b-a-curv,a+curv-b)
    influence=r.norm(u)/(r.norm(u)+1./255.**2)
    # Directional agreement in contribution space. Don't extrapolate through zero.
    share=np.sum(u*err,-1,keepdims=True)/np.maximum(r.norm(err),(.015625/255.)**2)
    support=np.clip(share,0.,1.)
    projected=err*support
    limits=np.maximum(0.,r.norm(err)-(.5/255.)**2)/(r.norm(err)+(1./255.)**2)
    proposals=dict(bridge=0.,flux=k*u+s*h,without_u=s*h,without_m=k*u,
        curve=s*influence*err,aligned=s*projected,bounded=s*projected*limits,
        reset=s*influence*err*limits)
    return {name:q+r.limit(q,d+extra)for name,extra in proposals.items()}

def packed(wall,op,phase,geo):
    alpha,pigment,_,_,ix,exposed,_=geo
    time,row,col=ix
    z=np.empty((*time.shape,2,4,3))
    states=[None,None]
    for t,(a,b) in enumerate(zip(alpha,pigment,strict=True)):
        slot=(t+phase)%2
        use,idx=np.where(time==t)
        for j,w in enumerate((wall,wall*(1-a)+b)):
            args,states[j]=blind.d.step(w,op,slot,0.,states[j])
            assert args[3] is None
            if idx.size:
                z[use,idx,j]=np.stack([args[k][row[idx],col[idx]]for k in (0,1,2,6)],-2)
    slot=((time+phase)%2)[...,None,None].astype(bool)
    z=estimates(*np.moveaxis(z,-2,0),slot)
    names=list(z)
    y=np.stack(list(z.values()),-2)
    assert np.isfinite(y).all() and np.min(y)>=0. and np.max(y)<=1.
    rows={}
    for code,v in [('raw',y*255.),('fp16_rgb8',np.rint(y.astype(np.float16).astype(float)*255.))]:
        e=v[:,:,1]-v[:,:,0]
        early=e[:3][exposed[:3]]
        step=e[1:3][exposed[1:3]]-e[:2][exposed[1:3]]
        vals=dict(trail=np.mean(abs(early),axis=(0,2)),peak=np.max(abs(early),axis=(0,2)),
            fluct=np.mean(abs(step),axis=(0,2)))
        for j in range(6):vals['age'+str(j+1)]=np.mean(abs(e[j][exposed[j]]),axis=(0,2))
        rows[code]={key:t.tolist()for key,t in vals.items()}
    return names,rows

def main():
    counts=0; results={}
    old=[json.loads((E/('blind_'+k+'.json')).read_text()) for k in ('echo','residual')]
    paths={hz:blind.path(hz)for hz in blind.RATES}
    for w,wall in blind.walls().items():
        for op in blind.q.MODELS:
            for phase in (0,1):
                for hz,geo in paths.items():
                    key=f'{w}/{op}/{phase}/{hz}'
                    names,rows=packed(wall,op,phase,geo)
                    for code,metrics in rows.items():
                        for field,values in metrics.items():
                            for j,prior in enumerate(old):
                                target=prior['cases'][key][code][field][prior['names'].index(names[j])]
                                assert abs(values[j]-target)<1.e-10,(key,code,field,j,values[j],target)
                                counts+=1
                    results[key]=rows
    assert len(results)==48 and counts==1728
    total={}
    for code in rows:
        by=total[code]={}
        for label in rows[code]:
            v=np.array([case[code][label]for case in results.values()])
            ref=np.array([case[code][label][0] for case in old[0]['cases'].values()])
            assert list(results)==list(old[0]['cases'])
            by[label]=dict(mean=v.mean(0).tolist(),worse=(v>ref[:,None]+1e-10).sum(0).tolist())
            if code=='fp16_rgb8':print(label,np.round(v.mean(0),5),by[label]['worse'])
    paths=['age.py','blind.py','residualmodel.py','echomodel.py','evidence/residualweights.json','evidence/weights.json','evidence/gradweights.json']
    out=dict(names=names,matches=counts,cases=results,measurements=total,
        sha256={p:hashlib.sha256((D/p).read_bytes()).hexdigest()for p in paths})
    (E/'age.json').write_text(json.dumps(out,allow_nan=False,separators=(',',':'))+'\n')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    main()
