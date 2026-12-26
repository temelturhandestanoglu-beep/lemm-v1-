"""Uninterrupted 2048-step tracks. Approximate pending update, no V3 history writes or exact internal gates."""
import quiet as q, json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import numpy as np
import model
N=2048
names=['V3','raw','blend','axis','soft']
def modes(args):
    x,a,b,u,s,other,own,trust,age,mv=args
    d,_,_=model.pieces(*args)
    e=(b-a if s else a-x)-own
    mag=abs(e).max(2)
    g=.25 if s else .50
    limit=2/255.
    w=1.-model.smooth(1/255.,5/255.,model.largest(mag))[...,None]
    fall=np.clip(.38*u,-limit,limit)
    # g_new and repaired values are not known to this display-only computation.
    # Only the peak-dependent part of soft is simulated, on the g_new=0 branch.
    blend=fall*(1.-w)+d*w
    extra=np.stack([d,blend,np.clip(d+g*e,-limit,limit),
                    np.clip(d+g*e*(1.-model.smooth(2/255.,6/255.,mag))[...,None],-limit,limit)])
    out=np.concatenate([(b+u)[None],q.sat(b+u+extra)])
    assert np.isfinite(out).all() and abs(out[1:]-out[0]).max()<=2/255.+1e-12
    return out
def scene(t,offset,dx):
    h=q.C+offset;v=q.R
    edge=.24*np.exp(-((h-30.75-.16*v)/.71)**2)
    field=np.stack([.4+.15*np.sin(.49*h+.25*v)+edge,.45+.14*np.cos(.34*h-.19*v)+edge,.47+.19*np.sin(.2*h-.52*v)],2)
    if t%128 in (94,95):field+=[.33,.22,.18]
    tr=np.ones((q.H,q.W));mv=np.zeros((q.H,q.W,2));mv[:,:,0]=dx
    return q.sat(field),tr,tr*0,mv,dx
def stream(op,phase):
    hist=None;off=0.;acc={};peak={}
    core=(q.C>18)&(q.C<q.W-19)&(q.R>4)&(q.R<q.H-5)
    for t in range(N):
        block=t//128;r=t%128
        speed=(.125,.375,.5,.625,.75,1.,.875,.25)[block%8]
        dx=(1 if 16<=r<29 else -1 if 40<=r<53 else 0)*speed
        off+=dx
        source=scene(t,off,dx)
        x=source[0];a=q.model(x,op);b=q.model(a,op);target=q.model(b,op)
        args,hist=q.observed((*source,a,b,target),t,phase,op,'long',hist)
        if 68<=r<=73:
            # Exactly one of the two reads, always B. Do not poison the stored next frame.
            x,A,B,u,s,other,own,tr,age,mv=args
            def corrupt(z):return np.where(((q.C>=29)&(q.C<55))[...,None],q.shift(z,5),z)
            if s==0:other=corrupt(other);B=q.sat(A+other)
            else:own=corrupt(own)
            args=x,A,B,q.boost(x,A,B),s,other,own,tr,age,mv
        e=modes(args)-target
        if t>=3:
            prior=np.array([q.shift(z,dx) for z in prev]) if dx else prev
            diff=(e-prior)[:,core]*255
            category=('moving' if dx else 'brake' if r in (29,30,53,54) else 'stale_B' if 68<=r<=75 else 'flash' if 94<=r<=99 else 'rest')
            f2=np.mean(diff*diff,axis=(1,2));acc.setdefault(category,[]).append(f2)
            peak.setdefault(category,[]).append(np.max(abs(diff),axis=(1,2)))
        prev=e
    assert sum(len(a) for a in acc.values())==N-3
    return {k:dict(n=len(v),temporal=np.sqrt(np.mean(v,0)).tolist(),max_frame=np.sqrt(np.max(v,0)).tolist(),
                   peak=np.max(peak[k],0).tolist()) for k,v in acc.items()}
if __name__=='__main__':
    data={}
    for op in q.MODELS:
        for phase in (0,1):
            data[f'{op}/{phase}']=stream(op,phase)
            print(op,phase,'done',flush=True)
    avg={k:np.mean([r[k]['temporal'] for r in data.values()],0).tolist() for k in next(iter(data.values()))}
    print(avg,flush=True)
    Path('longtest.json').write_text(json.dumps(dict(length=N,methods=names,mean=avg,results=data),indent=2,allow_nan=False)+'\n')
