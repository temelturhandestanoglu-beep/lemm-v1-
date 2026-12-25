"""kes.py KUME SAHNE KARE GUC x0 y0 w h BUYUT AD.. -> /dev/shm/r.png : ustte girdi, her yontemin gosterdigi (figurlu); altta NR'nin artisi (cikti - girdi, sigma 1) x4; en sagda figursuz V3"""
import sys,numpy as np,cv2; sys.path.insert(0,'/home/claude/hayalet/iz2'); from halka import *
km,sah,t,g,x0,y0,w,h,b,*adlar=sys.argv[1:]; t,x0,y0,w,h,b=map(int,(t,x0,y0,w,h,b)); J,W,H,L,B,K=yukle(km); i=J['ad'].index(sah)
G=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4'); G0=np.asarray(B[i+1,t,0]).reshape(H,W,4)[...,:3].astype('f4'); k=lambda z:cv2.resize(np.clip(z[y0:y0+h,x0:x0+w],0,255).astype('u1'),None,fx=b,fy=b,interpolation=cv2.INTER_NEAREST)
U,A=[k(G)],[k(np.full_like(G,128))]; ar=lambda o,g_:128+4*cv2.GaussianBlur(o-g_,(0,0),1.)
for a in adlar: O=np.memmap(f'/dev/shm/h/{km}-{a}-S{g}.raw','u1','r').reshape(-1,L,H,W,3); o=O[i,t].astype('f4'); U.append(k(o)); A.append(k(ar(o,G)))
O=np.memmap(f'/dev/shm/h/{km}-V3-S{g}.raw','u1','r').reshape(-1,L,H,W,3); o=O[i+1,t].astype('f4'); U.append(k(o)); A.append(k(ar(o,G0)))
cv2.imwrite('/dev/shm/r.png',np.vstack([np.hstack(U),np.hstack(A)])[...,::-1])
