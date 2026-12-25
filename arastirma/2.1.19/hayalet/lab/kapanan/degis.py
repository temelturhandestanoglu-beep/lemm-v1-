"""degis.py KUME SAHNE GUC A B : B - A, kare kare: acilan yerde (yas 1..6), figurde, uzakta; kac piksel 3 koddan fazla degisti"""
import sys,numpy as np,cv2; sys.path.insert(0,'/home/claude/hayalet/iz2'); from halka import *
km,sah,g,a,b=sys.argv[1:]; J,W,H,L,B,K=yukle(km); i=J['ad'].index(sah); LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4'); gor=lambda z,vx,vy,b=0:cv2.remap(z,xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=b)
O={x:np.memmap(f'/dev/shm/h/{km}-{x}-S{g}.raw','u1','r').reshape(-1,L,H,W,3) for x in(a,b)}; Y=np.full((H,W),99,'i2')
for t in range(1,L):
    vx,vy=J['yol'][sah][t]; f=gor((K[i,t-1]>0).astype('u1'),vx,vy)>0; y=gor(Y,vx,vy,99); Y=np.where(f,1,np.where(y<99,y+1,99)).astype('i2'); Y[K[i,t]>0]=0
    d=cv2.blur((O[b][i,t].astype('f4')-O[a][i,t].astype('f4'))@LU,(3,3)); print(f't{t} '+'  '.join(f"{ad}: {np.abs(d[m]).mean():5.2f} (>3: {int((np.abs(d[m])>3).sum()):5d})" for ad,m in [(f'yas{q}',Y==q) for q in range(1,6)]+[('figur',Y==0),('duvar',Y==99)] if m.sum()>50))
