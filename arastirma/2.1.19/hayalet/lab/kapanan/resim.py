"""resim.py KUME SAHNE KARE GUC AD.. -> /dev/shm/r.png : girdi, sonra her yontemin (figurlu - figursuz) parlaklik farki x8, acilan yer cercevesi"""
import sys,numpy as np,cv2; sys.path.insert(0,'/home/claude/hayalet/iz2'); from halka import *
km,sah,t,g,*adlar=sys.argv[1:]; t=int(t); J,W,H,L,B,K=yukle(km); i=J['ad'].index(sah); LU=np.array([.2126,.7152,.0722],'f4')
C=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3]; gor=[C[...,::-1].copy()]
for a in adlar:
    O=np.memmap(f'/dev/shm/h/{km}-{a}-S{g}.raw','u1','r').reshape(-1,L,H,W,3); l=cv2.GaussianBlur((O[i,t].astype('f4')-O[i+1,t].astype('f4'))@LU,(0,0),1.); l[K[i,t]>0]=0; im=np.clip(128+8*l,0,255).astype('u1'); gor.append(cv2.cvtColor(im,cv2.COLOR_GRAY2BGR))
    if a==adlar[0]: gor.insert(1,O[i,t][...,::-1].copy())
for q in range(1,4):
    if t-q>=0: pass
cv2.imwrite('/dev/shm/r.png',np.vstack([np.hstack(gor[:2]),np.hstack(gor[2:4])]) if len(gor)>=4 else np.hstack(gor))
