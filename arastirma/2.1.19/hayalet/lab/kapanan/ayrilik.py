"""ayrilik.py KUME GUC : figurlu kosuda, acilan pikselin cevresindeki (24 halka) NR artisinin ayrismasi. (a) duvarin butun yerleri, son karenin artislari; (b) ayni, 4x4 ortalama; (c) sapmanin saglam hali: ortanca mutlak sapma"""
import sys,numpy as np,cv2; sys.path.insert(0,'/home/claude/hayalet/iz2'); from halka import *
km,g=sys.argv[1:3]; J,W,H,L,B,K=yukle(km); LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4'); gor=lambda z,vx,vy,b=0:cv2.remap(z,xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=b)
O=np.memmap(f'/dev/shm/h/{km}-V3-S{g}.raw','u1','r').reshape(-1,L,H,W,3)
for i in range(0,len(J['ad']),2):
    U=[[],[],[],[]]
    for t in range(2,L):
        vx,vy=J['yol'][J['ad'][i]][t]; Cp=np.asarray(B[i,t-1,0]).reshape(H,W,4)[...,:3].astype('f4'); D=(O[i,t-1].astype('f4')-Cp)@LU; duv0=K[i,t-1]==0; Dt=gor(D,vx,vy); vis=gor(duv0.astype('u1'),vx,vy)>0; C=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4'); fig=K[i,t]>0; ac=(~vis)&~fig; ac[:8]=ac[-8:]=0; ac[:,:8]=ac[:,-8:]=0
        vis&=~fig; y,x=np.nonzero(ac)
        if len(y)<60: continue
        Dm=cv2.blur(Dt,(4,4)); v=np.full((24,len(y)),np.nan); w=v.copy(); s=np.zeros(len(y))
        for k,(dx,dy,p) in enumerate(HAL):
            a,b=y+dy,x+dx; ic=(a>=0)&(a<H)&(b>=0)&(b<W); a,b=np.clip(a,0,H-1),np.clip(b,0,W-1); ok=ic&vis[a,b]; v[k]=np.where(ok,Dt[a,b],np.nan); w[k]=np.where(ok,Dm[a,b],np.nan); q=(C[a,b]-C[y,x])/255; s+=np.where(ok,np.exp(-(q*q).sum(1)/.0016)*p,0)
        n=np.isfinite(v).sum(0); m=n>=4; U[0].append(np.nanstd(v[:,m],0)); U[1].append(np.nanstd(w[:,m],0)); U[2].append(np.nanmedian(np.abs(v[:,m]-np.nanmedian(v[:,m],0)),0)*1.48); U[3].append(s[m])
    U=[np.concatenate(u) for u in U]; print(f"{J['ad'][i]:9s} {g},00 "+'  '.join(f"{ad} "+'/'.join(f'{q:.1f}' for q in np.percentile(u,[10,25,50,75,90])) for ad,u in zip(('sapma','4x4','ortanca','halka'),U)))
