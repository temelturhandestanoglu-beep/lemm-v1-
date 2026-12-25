"""okuma3.py KUME : 'kim gizlemisti' sorusu piksellerin yuzde kacinda sorulur, renk farki esigine gore (agsiz, girdiden, titretmeli). Sart: 3x3 parlaklik farki > 2,55 kod ve en az bir renk uymuyor"""
import sys,numpy as np,cv2; sys.path.insert(0,'/home/claude/hayalet/iz2'); from halka import *
km=sys.argv[1]; J,W,H,L,B,K=yukle(km); LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4'); ES=(0,6,10,15,20,25,30)
print(' '*10+' '.join(f'>{e:<5d}' for e in ES)+' gercekten acilan')
for i in range(0,len(J['ad']),2):
    R=[];A=[]
    for t in range(3,L):
        C=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4'); P=np.asarray(B[i,t-1,0]).reshape(H,W,4)[...,:3].astype('f4'); mv=np.frombuffer(np.asarray(B[i,t,2]).tobytes(),'f2').reshape(H,W,-1)[...,:2].astype('f4')
        M=cv2.remap(P,xx+mv[...,0],yy+mv[...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); dl=cv2.blur((M-C)@LU,(3,3)); u=M-C; off=np.abs(dl[...,None]+u-(u@LU)[...,None]).max(-1); s=np.abs(dl)>2.55
        R.append([100*(s&(off>e)).mean() for e in ES]); vx,vy=J['yol'][J['ad'][i]][t]; A.append(100*((cv2.remap((K[i,t-1]>0).astype('u1'),xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT)>0)&(K[i,t]==0)).mean())
    print(f"{J['ad'][i]:9s} "+' '.join(f'{x:6.2f}' for x in np.mean(R,0))+f'   {np.mean(A):5.2f}')
