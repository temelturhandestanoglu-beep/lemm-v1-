"""kapihar.py KUME SAHNE GUC KARE -> /dev/shm/r.png ve ozet: golgelendiricinin gorecegi kapi degerleri (figurlu kosunun V3 artislarindan)"""
import sys,numpy as np,cv2; sys.path.insert(0,'/home/claude/hayalet/iz2'); from halka import *
km,sah,g,t=sys.argv[1:5]; t=int(t); J,W,H,L,B,K=yukle(km); i=J['ad'].index(sah); LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4')
ss=lambda a,b,x: (lambda q:q*q*(3-2*q))(np.clip((x-a)/(b-a),0,1))
O=np.memmap(f'/dev/shm/h/{km}-V3-S{g}.raw','u1','r').reshape(-1,L,H,W,3); C=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4'); D=(O[i,t].astype('f4')-C)@LU
vx,vy=J['yol'][sah][t]; onc=cv2.remap((K[i,t-1]>0).astype('u1'),xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT)>0; fig=K[i,t]>0; ac=onc&~fig; ac[:8]=ac[-8:]=0; ac[:,:8]=ac[:,-8:]=0
guv=~cv2.dilate(ac.astype('u1'),np.ones((3,3),'u1')).astype(bool)&~cv2.dilate(fig.astype('u1'),np.ones((3,3),'u1')).astype(bool); y,x=np.nonzero(ac)
s=np.zeros(len(y)); m=np.zeros((3,len(y)))
for dx,dy,p in HAL:
    a,b=y+dy,x+dx; ic=(a>=0)&(a<H)&(b>=0)&(b<W); a,b=np.clip(a,0,H-1),np.clip(b,0,W-1); q=(C[a,b]-C[y,x])/255; ok=guv[a,b]; s+=np.where(ok,np.exp(-(q*q).sum(1)/.0016)*p,0); d=D[a,b]; w=ok*p; m+=np.stack([w,w*d,w*d*d])
u=np.sqrt(np.maximum(m[2]/np.maximum(m[0],1e-3)-(m[1]/np.maximum(m[0],1e-3))**2,0)); k=ss(2,5,m[0])*ss(.2,1,s)*(1-ss(1.5,2.5,u))
print('acilan',len(y),'kapi ort',k.mean().round(3),'kapisi acik (>0,5) %',100*(k>.5).mean().round(3)); acik=k>.5
if acik.any(): print('acik olanlarda halka %10/50',np.percentile(s[acik],[10,50]).round(2),'ayrilik',np.percentile(u[acik],[50,90]).round(2),'sayi',np.percentile(m[0][acik],[10,50]).round(1))
im=(C*.4)[...,::-1].copy(); im[y,x]=np.stack([255*(1-k),0*k,255*k],1); im2=(C*.4)[...,::-1].copy(); im2[y,x]=np.stack([np.clip(u*40,0,255)]*3,1); im3=(C*.4)[...,::-1].copy(); im3[y,x]=np.stack([np.clip(s*60,0,255)]*3,1)
cv2.imwrite('/dev/shm/r.png',np.hstack([im,im2,im3])[:, :].astype('u1'))
