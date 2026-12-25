"""ayri.py KUME SAHNE GUC KARE A B -> /dev/shm/r.png : B - A (figurlu, parlaklik) x8, yaninda A'nin ve B'nin figursuzdan farki x8"""
import sys,numpy as np,cv2; sys.path.insert(0,'/home/claude/hayalet/iz2'); from halka import *
km,sah,g,t,a,b=sys.argv[1:]; t=int(t); J,W,H,L,B,K=yukle(km); i=J['ad'].index(sah); LU=np.array([.2126,.7152,.0722],'f4')
O={x:np.memmap(f'/dev/shm/h/{km}-{x}-S{g}.raw','u1','r').reshape(-1,L,H,W,3) for x in(a,b)}; f=K[i,t]>0
z=lambda l:cv2.cvtColor(np.clip(128+8*np.where(f,0,l),0,255).astype('u1'),cv2.COLOR_GRAY2BGR); y=lambda x,j=i:O[x][j,t].astype('f4')@LU
C=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3][...,::-1]
cv2.imwrite('/dev/shm/r.png',np.vstack([np.hstack([C,z(y(b)-y(a))]),np.hstack([z(y(a)-y(a,i+1)),z(y(b)-y(b,i+1))])]))
