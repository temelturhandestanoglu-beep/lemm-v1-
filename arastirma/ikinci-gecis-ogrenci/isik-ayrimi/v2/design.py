"""Compare causal correction constraints, development images only."""
import numpy as np
from gate import address

def smooth(a,b,x):
    z=np.clip((x-a)/(b-a),0,1)
    return z*z*(3-2*z)

def vector(a):
    # Luma and two independent colour differences in encoded source RGB.
    y=a@np.array([.2126,.7152,.0722],'f')
    return np.stack((y,a[...,0]-y,a[...,2]-y),-1)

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
        away=-dot(change)*255
        fade=smooth(0.,2.,away)
        chroma=np.ptp(c,axis=1,keepdims=True)
        stale=dot(fresh)*255
        moderate=smooth(2.,8.,np.max(abs(fresh),axis=-1,keepdims=True)*255)
        sat=smooth(.45,.7,chroma)
        measured=np.maximum(0,dot(fresh+change*fade))
        a=np.where(age[t,idx][:,None]==1,1.,.65).astype('f')
        # Only on high chroma and estimated excess in the old direction.
        shrink=sat*smooth(5.,18.,stale)*a
        unit=prior[idx]-c
        unit/=np.maximum(np.linalg.norm(unit,axis=1,keepdims=True),1e-5)
        variants={
            'Guard':base+change*fade,
            'Mild':base+change*fade*moderate,
            'Chroma':base+change*fade*moderate-.30*shrink*(fresh+change*fade*moderate),
            'Axis':base+change*fade*moderate-shrink*unit*np.minimum(.45*measured,12/255),
            'Mix':base+change*np.maximum(fade,sat)*moderate-.25*shrink*(fresh+change*np.maximum(fade,sat)*moderate),
        }
        for name in which:result[name][t,idx]=np.clip(variants[name],0,1).astype('f2').astype('f')
    return result
