"""vektor.py KUME : verilen vektorler dogru mu: onceki kare tasinir, gorunen yerde fark gren duzeyinde olmali (duvar | figur)"""
import json,sys,numpy as np,cv2
KM=sys.argv[1]; j=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L,n=j['W'],j['H'],j['L'],len(j['ad']); m=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(n,L,4*H*W*4); K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(n,L,H,W); P=W*H; yy,xx=np.mgrid[:H,:W].astype('f4')
for i in range(n):
    r=[]
    for t in range(1,L):
        g=lambda q:m[i,q,:P*4].reshape(H,W,4)[...,:3].astype('f4').mean(-1); mv=np.frombuffer(m[i,t,P*8:P*12].tobytes(),'<f2').reshape(H,W,2).astype('f4'); w=lambda z,f:cv2.remap(z,xx+mv[...,0],yy+mv[...,1],f,borderMode=cv2.BORDER_REPLICATE); jx,jy=(j['jit'][t%16] if 'jit' in j else (0,0)); px,py=(j['jit'][(t-1)%16] if 'jit' in j else (0,0)); wj=cv2.remap(g(t-1),xx+mv[...,0]+jx-px,yy+mv[...,1]+jy-py,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
        ic=(xx+mv[...,0]>2)&(xx+mv[...,0]<W-3)&(yy+mv[...,1]>2)&(yy+mv[...,1]<H-3); k0,k1=w((K[i,t-1]>0).astype('u1'),cv2.INTER_NEAREST),(K[i,t]>0).astype('u1'); e=lambda z:cv2.erode(z.astype('u1'),np.ones((9,9),'u1'))>0; d=np.abs(cv2.blur(g(t),(3,3))-cv2.blur(wj,(3,3))); a=e((k0==0)&(k1==0))&ic; b=e((k0>0)&(k1>0))&ic; r.append((d[a].mean() if a.any() else np.nan,np.percentile(d[a],99) if a.any() else np.nan,d[b].mean() if b.any() else np.nan))
    print(j['ad'][i],'duvar ort %.2f %%99 %.1f | figur ort %.2f'%tuple(np.nanmean(r,0)),'en kotu kare duvar %.2f'%np.nanmax([q[0] for q in r]))
