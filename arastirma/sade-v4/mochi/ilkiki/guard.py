"""Exploratory follow-up after viewing BOTH models. CPU reference on V3 RGB8.
One rule for every power and network. No labels, feedback into V3 or lookahead.
"""
import numpy as np
from region import components, offsets
from select_depth import disocclusion


def proposal(old, d):
    """One step in the channel with largest old-foreground contrast."""
    axes=old/np.linalg.norm(old,axis=-1,keepdims=True).clip(1)
    direction=axes.mean(0)
    k=int(np.argmax(np.abs(direction)))
    if abs(direction[k])<.6:
        return None
    center=np.median(d,axis=0)
    toward=center*np.sign(direction)
    primary=toward[k]
    others=np.delete(toward,k)
    projected=(d*axes).sum(-1)
    strong=(toward.min()>=.25 and np.quantile(projected,.1)>=1.5)
    if not strong:
        # An isolated chromatic excursion needs support from other channels.
        # Separate a strong positive trail and an undershoot in the main channel.
        bias=d[:,k]-np.delete(d,k,axis=1).mean(1)
        vote=np.sign(center[k])
        if np.median(bias)*vote<1 or (bias*vote>.5).mean()<2/3:
            return None
        trail=primary>=2 and others.max()>=.5
        reverse=primary<=-.5 and others.min()>=.5
        if not (trail or reverse):
            return None
    shift=np.zeros(3,np.int32)
    shift[k]=-int(np.sign(center[k]))
    return shift


def protect(raw,v3,step,z,flat):
    """Withdraw proposals that erase or invert adjacent RGB/opponent edges.
    Recheck neighbours after each withdrawal. Return V3 if the guard does not settle.
    """
    base=v3.astype(np.int32)
    rgb=raw.astype(np.int32)
    step=step.copy()
    def chroma(c):
        return c[:,::2]-c[:,1:2]
    for _ in range(max(z.shape)+1):
        bad=np.zeros_like(z,bool)
        for a,b in ((np.s_[:,:-1],np.s_[:,1:]),(np.s_[:-1,:],np.s_[1:,:])):
            mask=np.any(step[a]!=step[b],axis=-1) & (np.abs(z[a]-z[b])<.02)
            if not mask.any():
                continue
            guide=rgb[a][mask]-rgb[b][mask]
            old=base[a][mask]-base[b][mask]
            new=old+step[a][mask]-step[b][mask]
            veto=np.zeros(len(old),bool)
            for u,v,r in [(old,new,guide),(chroma(old),chroma(new),chroma(guide))]:
                veto|=np.all(v==0,-1) & np.any(u!=0,-1)
                veto|=(u*v).sum(1)<0
                veto|=((v*r).sum(1)<0)&((u*r).sum(1)>=0)
            if flat:
                veto|=((old==0)&(guide==0)&(new!=0)).any(1)
            bad[a][mask]|=veto
            bad[b][mask]|=veto
        if not bad.any():
            return step
        step[bad]=0
    return np.zeros_like(step)


def repair(raw,v3,flow,z,flat=True):
    age=disocclusion(raw,flow,z)
    out=v3.copy()
    changed=np.zeros_like(age)
    for t in range(1,len(raw)):
        rgb=raw[t].astype(np.int32)
        still=(np.abs(flow[t]).max(-1)<.05)&(z[t]>=0)&(z[t]<=1)
        valid=still & (age[t]>0)
        valid &= (age[t]!=2) | (np.abs(flow[t-1]).max(-1)<.05)
        if not valid.any():
            continue
        donors=still & (np.abs(rgb-raw[t-1]).max(-1)<=2) & (np.abs(z[t]-z[t-1])<.01)
        donors &= (age[t]==0)&(age[t-1]==0)
        bucket=(np.clip(np.nan_to_num(z[t]),0,1)*32).astype(np.int64)
        diff,trust=offsets(rgb,v3[t],bucket,donors,valid)
        delta=np.zeros_like(rgb)
        for a in (1,2):
            for y,x in components(valid & (age[t]==a),rgb,bucket):
                reliable=trust[y,x]
                if reliable.mean()<.9:
                    continue
                old=raw[t-a,y,x].astype(np.float64)-rgb[y,x]
                step=proposal(old[reliable],diff[y,x][reliable])
                if step is None:
                    continue
                candidate=v3[t,y,x].astype(np.int32)+step
                if candidate.max()>255 or candidate.min()<0:
                    continue
                if a==2 and ((out[t-1,y,x].astype(np.int32)-v3[t-1,y,x])*step<0).any():
                    continue
                delta[y,x]=step
        if delta.any():
            safe=protect(rgb,v3[t],delta,z[t],flat)
            out[t]=(v3[t].astype(np.int32)+safe).astype('u1')
            changed[t]=np.where(safe.any(-1),age[t],0)
    return out,changed
