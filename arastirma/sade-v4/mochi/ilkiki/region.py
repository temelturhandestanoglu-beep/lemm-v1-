"""Two-frame colour offset on a connected static surface, offline RGB8 reference.
No background twin, learned parameters, future images or fixed scene coordinates.
"""
import numpy as np
from select_depth import disocclusion


def components(mask, rgb, bucket):
    """4-connected surfaces, separated by depth bucket and strong raw edges."""
    h,w=mask.shape
    live=mask.copy()
    for y,x in zip(*np.nonzero(mask)):
        if not live[y,x]:
            continue
        live[y,x]=False
        todo=[(y,x)]
        for j,k in todo:
            for a,b in ((j-1,k),(j+1,k),(j,k-1),(j,k+1)):
                if 0<=a<h and 0<=b<w and live[a,b] and bucket[j,k]==bucket[a,b]:
                    if np.max(np.abs(rgb[j,k]-rgb[a,b]))<=40:
                        todo.append((a,b))
                        live[a,b]=False
        if len(todo)>=64:
            yield tuple(np.array(todo).T)


def offsets(rgb, nr, bucket, donors, active):
    """Compare NR contributions at the same quantized raw RGB and depth."""
    use=donors|active
    key=(rgb[use]//4)@np.array([65536,256,1]) + bucket[use]*(1<<24)
    _,idx=np.unique(key,return_inverse=True)
    idx=idx.ravel()
    count=np.bincount(idx,weights=donors[use])
    inc=nr[use].astype(np.float64)-rgb[use]
    sums=np.stack([np.bincount(idx,weights=donors[use]*v) for v in inc.T],axis=1)
    residual=np.zeros(rgb.shape,np.float64)
    residual[use]=inc-(sums/np.maximum(count[:,None],1))[idx]
    trusted=np.zeros(use.shape,bool)
    trusted[use]=count[idx]>=16
    return residual,trusted


def repair(raw,v3,flow,z,paired=False):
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
        for a in (1,2):
            for y,x in components(valid & (age[t]==a),rgb,bucket):
                reliable=trust[y,x]
                if reliable.mean()<.9:
                    continue
                old=raw[t-a,y,x].astype(np.float64)-rgb[y,x]
                direction=(old/np.linalg.norm(old,axis=-1,keepdims=True).clip(1)).mean(0)
                k=np.argmax(np.abs(direction))
                if abs(direction[k])<.6:
                    continue
                d=diff[y,x][reliable]
                signal=d[:,k]-np.delete(d,k,axis=1).mean(1)
                med=np.median(signal)
                sign=int(np.sign(med))
                if abs(med)<1 or (signal*sign>.5).mean()<2/3:
                    continue
                if sign*np.median(d[:,k])<(.25 if paired else .5):
                    continue
                step=np.zeros(3,dtype=np.int16)
                step[k]=-sign
                if paired:
                    # Allow one compensating channel only if its discrepancy
                    # is large, opposite and contributes less luminance.
                    luma=np.array([.2126,.7152,.0722])
                    others=np.where(luma<luma[k],-sign*np.median(d,axis=0),0.)
                    j=others.argmax()
                    if others[j]>=1.5:
                        step[j]=sign
                corrected=v3[t,y,x].astype(np.int16)+step
                if corrected.max()>255 or corrected.min()<0:
                    continue
                # Do not introduce a second-frame sign change.
                if a==2 and ((out[t-1,y,x].astype(np.int16)-v3[t-1,y,x])*step<0).any():
                    continue
                out[t,y,x]=corrected.astype('u1')
                changed[t,y,x]=a
    return out,changed
