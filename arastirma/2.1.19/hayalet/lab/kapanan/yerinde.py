"""yerinde.py KUME : acilan yerde (gecen kare figur) adim 0'in 'yerinde' (stay) ve 'looks' degerleri; hangi yol ne kadar pikselde"""
import sys,numpy as np,cv2; sys.path.insert(0,'/home/claude/hayalet/iz2'); from halka import *
km=sys.argv[1]; J,W,H,L,B,K=yukle(km); LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4'); ss=lambda a,b,x:(lambda q:q*q*(3-2*q))(np.clip((x-a)/(b-a),0,1))
al=lambda z,vx,vy:cv2.remap(z,xx+vx,yy+vy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
for i in range(0,len(J['ad']),2):
    S=[]
    for t in range(1,L):
        vx,vy=J['yol'][J['ad'][i]][t]; c=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4')/255; p=np.asarray(B[i,t-1,0]).reshape(H,W,4)[...,:3].astype('f4')/255
        ac=(cv2.remap((K[i,t-1]>0).astype('u1'),xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT)>0)&(K[i,t]==0); ac[:8]=ac[-8:]=0; ac[:,:8]=ac[:,-8:]=0
        yp=K[i,t-1]>0   # gecen kare burada (ekranin bu yerinde) figur mu vardi
        l=cv2.blur(c@LU,(3,3)); pm=al(p,vx,vy); em=np.abs(l-cv2.blur(pm@LU,(3,3))); es=np.abs(l-cv2.blur(p@LU,(3,3))); st=ss(0,.03,em-es); e=np.abs(c-(pm*(1-st[...,None])+p*st[...,None])).max(2); mx=cv2.dilate(c,np.ones((3,3))); mn=cv2.erode(c,np.ones((3,3))); ed=(mx-mn)@LU
        bad=np.maximum(ss(.025,.10,np.minimum(es,em)),ss(.04,.15,e-.18*ed)); lo=1-bad; far=ss(30/255,45/255,np.abs((cv2.blur(pm@LU,(3,3))-l)[...,None]+(pm-c)-((pm-c)@LU)[...,None]).max(2))
        m=ac; S.append([m.sum(),(st[m]>.5).sum(),((st[m]>.5)&(lo[m]>.75)).sum(),(lo[m]<.75).sum(),(far[m]>.5).sum(),((st[m]>.5)&(lo[m]>.75)&(far[m]>.5)&yp[m]).sum(),(yp[m]).sum()])
    S=np.array(S).sum(0); print(f"{J['ad'][i]:9s} acilan {S[0]:6d}  yerinde>0,5 %{100*S[1]/S[0]:5.1f}  yerinde ve uyuyor %{100*S[2]/S[0]:5.1f}  uymuyor (halka) %{100*S[3]/S[0]:5.1f}  uzak renk %{100*S[4]/S[0]:5.1f}  gecen kare o noktada figur %{100*S[6]/S[0]:5.1f}")
