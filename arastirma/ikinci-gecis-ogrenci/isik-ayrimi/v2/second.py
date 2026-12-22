"""Development follow-up. Avoid reversing saturation when the base correction is strong."""
from design import smooth,vector,address
import numpy as np
def limits(x,mv,s,age,local,which):
    result={name:s.copy() for name in which}
    prior=np.zeros_like(x[0])
    for t in range(1,len(x)):
        y,u,ok=address(mv[t])
        prior=np.where((age[t]==1)[...,None],x[t-1,y,u],prior[y,u])
        idx=(age[t]>0)&(age[t]<=2)&ok
        if not idx.any():continue
        c=x[t,idx]
        base=s[t,idx]
        change=local[t,idx]-base
        fresh=base-c
        direction=vector(prior[idx]-c)
        direction/=np.maximum(np.linalg.norm(direction,axis=-1,keepdims=True),1e-5)
        dot=lambda v:(vector(v)*direction).sum(-1,keepdims=True)
        amp=lambda v:np.max(abs(v),axis=-1,keepdims=True)*255
        chroma=np.ptp(c,axis=1,keepdims=True)
        stale=dot(fresh)*255
        # Restrict large changes in the old colour direction on weak signals.
        away=-dot(change)*255
        strong=smooth(12.,36.,amp(fresh))
        pale=smooth(.02,.08,np.minimum(c.max(1,keepdims=True),1-c.min(1,keepdims=True)))
        guard=smooth(-.25,1.25,away)
        guard=np.maximum(guard,strong*pale)
        strength=smooth(1.5,5.,amp(change))
        sat=smooth(.45,.7,chroma)
        a=np.where(age[t,idx][:,None]==1,1.,.65).astype('f')
        shrink=sat*smooth(5.,18.,stale)*a
        raw=fresh+change*guard
        cap=1-smooth(24.,52.,amp(fresh))
        scarce=1-smooth(.25,2.5,amp(change))
        v={
        'Soft':base+change*guard,
        'Quiet':base+change*guard*strength,
        'Bound':base+change*guard-.30*raw*shrink*cap,
        'Sparse':base+change*guard-.30*raw*shrink*cap*scarce,
        'Blend':base+change*guard*strength-.30*raw*shrink*cap*scarce,
        'Shrink':base+change*guard-.25*raw*shrink*scarce,
        }
        for name in which:result[name][t,idx]=np.clip(v[name],0,1).astype('f2').astype('f')
    return result
