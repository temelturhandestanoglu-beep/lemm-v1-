"""fark.py KUME AD : acilan yerde (yas 1..3) yayimlanan Sade (V3) ile AD'in hatasi, piksel ozelligine gore. Hata = figurlu - figursuz, parlaklik, sigma 3 ile acilan yerin icinde ortalanmis (olcunun kendi ilk adimi)."""
import sys,numpy as np,cv2; sys.path.insert(0,'/home/claude/hayalet/iz2'); from halka import *
km,ad=sys.argv[1],sys.argv[2]; J,W,H,L,B,K=yukle(km); LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4'); gor=lambda z,vx,vy,b=0:cv2.remap(z,xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=b)
def ceyrek(Y):   # 5x5'in en duz 3x3 ceyreginin sapmasi (kod)
    m=cv2.blur(Y,(3,3)); s=np.sqrt(np.maximum(cv2.blur(Y*Y,(3,3))-m*m,0)); r=[cv2.warpAffine(s,np.float32([[1,0,-a],[0,1,-b]]),(W,H),borderMode=cv2.BORDER_REPLICATE) for a in(-1,1) for b in(-1,1)]; return np.min(r,0)
for g in '23':
    O={a:np.memmap(f'/dev/shm/h/{km}-{a}-S{g}.raw','u1','r').reshape(-1,L,H,W,3) for a in('V3',ad)}
    for i in range(0,len(J['ad']),2):
        Y=np.full((H,W),99,'i2'); T=[]
        for t in range(1,L):
            vx,vy=J['yol'][J['ad'][i]][t]; f=gor((K[i,t-1]>0).astype('u1'),vx,vy)>0; y=gor(Y,vx,vy,99); Y=np.where(f,1,np.where(y<99,y+1,99)).astype('i2'); Y[K[i,t]>0]=0
            if t<3: continue
            C=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4')/255; f5=cv2.dilate((K[i,t]>0).astype('u1'),np.ones((5,5),'u1'))>0; ken=np.zeros((H,W),bool); ken[8:-8,8:-8]=1; ic=(Y>=1)&(Y<=3)&~f5&ken
            if ic.sum()<60: continue
            e={}
            for a in O:
                l=(O[a][i,t].astype('f4')-O[a][i+1,t].astype('f4'))@LU; w=cv2.GaussianBlur(ic.astype('f4'),(0,0),3.); e[a]=cv2.GaussianBlur(l*ic,(0,0),3.)/np.maximum(w,1e-3); dd=(Y>3)&~f5&ken; ww=cv2.GaussianBlur(dd.astype('f4'),(0,0),14.); e[a]=e[a]-cv2.GaussianBlur(l*dd,(0,0),14.)/np.maximum(ww,1e-3)
            y,x=np.nonzero(ic&(Y==1)); s=np.zeros(len(y)); s1=np.zeros(len(y)); s2=np.zeros(len(y)); u=np.zeros((3,len(y))); u4=np.zeros((3,len(y))); D=((O['V3'][i+1,t].astype('f4')-np.asarray(B[i+1,t,0]).reshape(H,W,4)[...,:3].astype('f4'))@LU); guv=~(ic&(Y==1))&~f5; D4=cv2.blur(D,(4,4))
            for dx,dy,p in HAL: a_,b_=np.clip(y+dy,0,H-1),np.clip(x+dx,0,W-1); q=C[a_,b_]-C[y,x]; w_=np.where(guv[a_,b_],np.exp(-(q*q).sum(1)/.0016)*p,0); d_=D[a_,b_]; s+=w_; s1+=w_*d_; s2+=w_*d_*d_; g_=guv[a_,b_]*p; u+=np.stack([g_,g_*d_,g_*d_*d_]); d4=D4[a_,b_]; u4+=np.stack([g_,g_*d4,g_*d4*d4])
            c=ceyrek((C@LU)*255)[y,x]; m_=s1/np.maximum(s,1e-4); sap=np.sqrt(np.maximum(s2/np.maximum(s,1e-4)-m_*m_,0)); sap[s<.3]=999; um=u[1]/np.maximum(u[0],1e-4); us=np.sqrt(np.maximum(u[2]/np.maximum(u[0],1e-4)-um*um,0)); um4=u4[1]/np.maximum(u4[0],1e-4); us4=np.sqrt(np.maximum(u4[2]/np.maximum(u4[0],1e-4)-um4*um4,0)); gercek=np.abs(cv2.GaussianBlur(D,(0,0),2.)[y,x]-m_); gercek[s<.3]=999; Go=np.asarray(B[i,t-1,0]).reshape(H,W,4)[...,:3].astype('f4'); Gm=cv2.blur(np.dstack([gor(Go[...,j],vx,vy) for j in range(3)]),(3,3)); Cm=cv2.blur(C*255,(3,3)); dl=((Gm-Cm)@LU)[y,x]; dr=np.abs(Gm-Cm).max(-1)[y,x]; T.append(np.stack([s,c,e['V3'][y,x],e[ad][y,x],sap,us,gercek,dl,dr,Cm[y,x]@LU,us4,u4[0]],1))
        T=np.concatenate(T); np.save(f"/dev/shm/U-{J['ad'][i]}-{g}.npy",T.astype('f4')); v,z=np.abs(T[:,2]),np.abs(T[:,3])
        print(f"{J['ad'][i]:9s} {g},00 n={len(T)}  |hata| V3 {v.mean():.2f} {ad} {z.mean():.2f}")
        for nm,k,sin in(('halka',0,(-1,.2,1,2,4,99)),('fark-l',7,(-300,-150,-100,-75,-50,-30,-15,0,15,30,50,75,100,300)),('fark-r',8,(-1,10,20,30,45,60,80,110,150,300)),('genel4',10,(-1,.5,.75,1,1.25,1.5,2,2.5,3,4,6,999)),('genel',5,(-1,1,1.5,2,2.5,3,4,6,999)),('duvar',9,(-1,20,40,60,80,110,150,300))):
            print(f'   {nm:6s}'+' '.join(f"[{lo:g}-{hi:g}] %{100*m.mean():.0f}: {v[m].mean():.2f}>{z[m].mean():.2f}" for lo,hi in zip(sin,sin[1:]) for m in [(T[:,k]>lo)&(T[:,k]<=hi)] if m.sum()>150))
