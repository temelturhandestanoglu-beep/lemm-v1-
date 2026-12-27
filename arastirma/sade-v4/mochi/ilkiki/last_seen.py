"""Static-surface control. Uses only measured, uncorrected V3. No second inference."""
import numpy as np
from select_depth import disocclusion

def repair(raw, v3, flow, depth):
    # Reuse only the same still surface that was stable for two observations
    # immediately before occlusion. Two frames of new visibility are eligible.
    age=disocclusion(raw,flow,depth)
    out=v3.copy()
    shift=np.zeros_like(age)
    y,x=np.indices(age.shape[1:])
    rgb=v3.astype(np.int16)
    for t in range(1,len(raw)):
        # Each center is independent. Do not propagate a repaired value.
        yy,xx=np.nonzero(age[t])
        if len(xx)==0: continue
        delta=np.zeros(len(xx),np.int16)
        now=rgb[t,yy,xx]
        surface=raw[t,yy,xx]
        stationary=(np.abs(flow[t,yy,xx]).max(-1)<.05)
        previous_seen=stationary.copy()
        new=(age[t,yy,xx]==1)
        # On the second frame the last measurement was already exposed.
        search=new|(np.abs(flow[t-1,yy,xx]).max(-1)<.05)
        for k in range(t-1,max(0,t-12),-1):
            pending=search & previous_seen & ((k<t-1)|new)
            same=(np.abs(depth[k,yy,xx]-depth[t,yy,xx])<.005)
            found=same & pending
            previous_seen[pending & ~(depth[k,yy,xx]<depth[t,yy,xx]-.025)]=False
            if not np.any(found): continue
            for i in (k,k-1):
                found &= (np.max(np.abs(flow[i,yy,xx]),-1)<.05)
                found &= (raw[i,yy,xx]==surface).all(-1)
                found &= (np.abs(depth[i,yy,xx]-depth[t,yy,xx])<.005)
                found &= age[i,yy,xx]==0
            d0=rgb[k,yy,xx]-now
            d1=rgb[k-1,yy,xx]-now
            # Require agreement for all channels between independent observations.
            found &= np.abs(d0-d1).max(-1)<=2
            pos=found & (np.minimum(d0,d1).min(-1)>=1) & (np.minimum(d0,d1).sum(-1)>=6)
            neg=found & (np.maximum(d0,d1).max(-1)<=-1) & (np.maximum(d0,d1).sum(-1)<=-6)
            delta[pos]=1
            delta[neg]=-1
        hit=delta!=0
        out[t,yy,xx]=(now+delta[:,None]).astype(np.uint8)
        shift[t,yy[hit],xx[hit]]=age[t,yy[hit],xx[hit]]
    return out,shift

