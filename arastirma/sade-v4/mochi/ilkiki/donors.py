import numpy as np
from select_depth import disocclusion

def repair(raw,v3,flow,z,threshold=4.5):
    age=disocclusion(raw,flow,z)
    out=v3.copy()
    T,H,W=age.shape
    changed=np.zeros_like(age)
    # For static surfaces compare with identical colour patches elsewhere in the same frame.
    for t in range(1,T):
        still=(np.abs(flow[t]).max(-1)<.05)
        if H<3 or W<3 or not np.any((age[t]>0)&still): continue
        static=(np.abs(z[t]-z[t-1])<.005)&(raw[t]==raw[t-1]).all(-1)&still&(age[t]==0)
        # Sort repeated colours and quantized depths. Require current 3x3 patch agreement.
        rgb=raw[t].astype(np.int64)
        key=rgb[...,0]+256*rgb[...,1]+65536*rgb[...,2]+(np.rint(np.clip(np.nan_to_num(z[t]),0,1)*100).astype(np.int64)<<24)
        key=np.lib.stride_tricks.sliding_window_view(key,(3,3)).reshape(H-2,W-2,-1)
        hv=np.zeros((H,W),np.int64)
        for k in range(9):
            hv[1:-1,1:-1]=hv[1:-1,1:-1]*1000003+key[...,k]
        eligible=np.lib.stride_tricks.sliding_window_view(static,(3,3)).all((-1,-2))
        sy,sx=np.nonzero(eligible); sy+=1;sx+=1
        ns=hv[sy,sx].argsort(kind='stable')
        sy,sx=sy[ns],sx[ns]
        keys=hv[sy,sx]
        if not keys.size: continue
        for a in (1,2):
            valid_age=still if a==1 else still&(np.abs(flow[t-1]).max(-1)<.05)
            yy,xx=np.nonzero((age[t]==a)&valid_age)
            start=np.searchsorted(keys,hv[yy,xx])
            end=np.searchsorted(keys,hv[yy,xx],side='right')
            valid=(end-start>=8)&(xx>0)&(xx<W-1)&(yy>0)&(yy<H-1)
            if not valid.any(): continue
            yy,xx,start,end=(v[valid] for v in (yy,xx,start,end))
            idx=start[:,None]+((end-start)[:,None]*(np.arange(8)+.5)/8).astype(np.int32)
            hy,hx=sy[idx],sx[idx]
            exact=(key[hy-1,hx-1]==key[yy-1,xx-1,None]).all(-1)
            d=v3[t,hy,hx].astype(np.int16)-v3[t,yy,xx,None]
            # Project onto direction of the past occluder.
            old=raw[t-a,yy,xx].astype(np.float32)-raw[t,yy,xx]
            unit=old/np.linalg.norm(old,axis=-1,keepdims=True).clip(1)
            selector=np.eye(3,dtype=np.int16)[np.abs(unit).argmax(-1)]
            step=(unit*selector).sum(-1)
            keydelta=(selector[:,None,:]*d).sum(-1)
            d=(d*unit[:,None,:]).sum(-1)*np.sign(step[:,None])
            exact &= (keydelta*np.sign(d)>=1) & (abs(step[:,None])>=.60)
            ds=np.where(exact,d,0)
            consensus=((ds>=threshold*abs(step[:,None])).sum(-1)>=8).astype(np.int16)-((ds<=-threshold*abs(step[:,None])).sum(-1)>=8)
            before=v3[t,yy,xx].astype(np.int32)
            pix=before+consensus[:,None]*selector
            for dy,dx in ((-1,0),(1,0),(0,-1),(0,1)):
                around=v3[t,yy+dy,xx+dx]
                high=before-around
                after=pix-around
                safe=(high*after).sum(-1)>0
                donor_diff=v3[t,hy,hx].astype(np.int32)-v3[t,hy+dy,hx+dx]
                safe &= (((after[:,None,:]*donor_diff).sum(-1)>=0) | ((high[:,None,:]*donor_diff).sum(-1)<0)).all(-1)
                consensus[~safe]=0
            ok=(consensus!=0)&(pix.max(-1)<=255)&(pix.min(-1)>=0)
            out[t,yy[ok],xx[ok]]=pix[ok]
            changed[t,yy[ok],xx[ok]]=a
    return out,changed
