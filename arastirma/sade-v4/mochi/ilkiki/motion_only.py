"""No-depth companion to the frozen display experiment.
Stationary background only. No guessed depth, no restoration without motion.
"""
import numpy as np
from guard import components,offsets,proposal,protect


def expose(raw,flow):
    """Require moving and stationary pixels claiming the same old address.
    Reject cuts and ambiguous motions. Do not propagate across a missing frame.
    """
    age=np.zeros(raw.shape[:3],np.uint8)
    if flow is None:
        return age
    if flow.shape!=(*age.shape,2):
        raise ValueError("motion must be [T,H,W,2] in previous-frame pixels")
    _,h,w=age.shape
    y,x=np.indices((h,w))
    for t in range(1,len(raw)):
        f=flow[t].astype('f4')
        length=np.max(np.abs(f),axis=-1)
        valid=np.isfinite(f).all(-1)&(length<max(h,w))
        if not np.any(valid&(length>=1.)):
            continue
        dx,dy=np.rint(np.where(valid[...,None],f,0)).astype(np.int32).transpose(2,0,1)
        qy,qx=y+dy,x+dx
        valid&=(qy>=0)&(qx>=0)&(qy<h)&(qx<w)
        qy,qx=qy.clip(0,h-1),qx.clip(0,w-1)
        error=np.abs(raw[t].astype('i2')-raw[t-1,qy,qx]).max(-1)
        follows=valid&(error<=14)
        if follows.sum()<.55*h*w:
            continue
        moving=follows&(length>=1.)
        if not moving.any():
            continue
        claims=np.zeros((h,w),np.int32)
        np.add.at(claims,(qy[moving],qx[moving]),1)
        still=valid&(length<.05)
        first=still&(error>=32)&(claims==1)
        age[t,first]=1
        same=still&follows&(age[t-1]==1)
        # A tracked moving pixel must still be nearby for a second-frame correction.
        pad=np.pad(moving.astype(np.int32),((1,0),(1,0))).cumsum(0).cumsum(1)
        yy,xx=np.nonzero(same)
        if len(xx):
            radius=int(np.clip(np.ceil(2*np.percentile(length[moving],90)),2,64))
            low_y,high_y=(yy-radius).clip(min=0),(yy+radius+1).clip(max=h)
            low_x,high_x=(xx-radius).clip(min=0),(xx+radius+1).clip(max=w)
            n=pad[high_y,high_x]+pad[low_y,low_x]-pad[low_y,high_x]-pad[high_y,low_x]
            age[t,yy[n>0],xx[n>0]]=2
    return age


def repair(raw,v3,flow,boundary_filter=protect):
    age=expose(raw,flow)
    changed=np.zeros_like(age)
    out=v3.copy()
    for t in range(1,len(raw)):
        eligible=age[t]>0
        if not eligible.any():
            continue
        rgb=raw[t].astype(np.int32)
        still=np.max(np.abs(flow[t]),-1)<.05
        donors=still & (np.abs(rgb-raw[t-1]).max(-1)<=2) & ~eligible & (age[t-1]==0)
        group=np.zeros(still.shape,np.int64)
        diff,trust=offsets(rgb,v3[t],group,donors,eligible)
        delta=np.zeros_like(rgb)
        for a in (1,2):
            for y,x in components(age[t]==a,rgb,group):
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
            # Use the motion class boundary in place of the depth boundary.
            safe=boundary_filter(rgb,v3[t],delta,still.astype(np.int32),True)
            out[t]=(v3[t].astype(np.int32)+safe).astype('u1')
            changed[t]=np.where(safe.any(-1),age[t],0)
    return out,changed
