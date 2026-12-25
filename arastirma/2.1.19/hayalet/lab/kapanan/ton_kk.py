"""ton_kk.py AD.. : kask-karsi, zorunlu ucuncu sinirin kendisi (3,00; 2,00'de G2 dayanak degil) ve kare kare: tonun hatasi, NR etkisi bandda / uzakta. + golgelendiricinin gorecegi pay (denk olanlar), urun kuraliyla"""
import sys; sys.path[:0]=['/home/claude/iz/dal/arastirma/claude-ogrenilmis-gecis/cizgi','/home/claude/hayalet/iz2']
import numpy as np,cv2,olcgen as o
AD=sys.argv[1:]; D='/dev/shm/'; W,H=o.W,o.H; S=o.Sinav(D+'yeni3.bin',{},'/home/claude/sade/kayit/yeni3-G2.raw'); LU=o.LU; G=S.oku('G2'); L=S.L; from halka import HAL
ss=lambda a,b,x:(lambda q:q*q*(3-2*q))(np.clip((x-a)/(b-a),0,1)); gor=lambda z,vx,vy,b=0:cv2.remap(z,o.xx+vx,o.yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=b)
def pay(V,t):
    mv=S.mvv(0,t); K1=S.kt[0,t-1]>0; K0=S.kt[0,t]>0; vx=float(mv[...,0][~K0].max() if mv[...,0][~K0].max()>0 else mv[...,0][~K0].min()); C=S.gir(0,t); Cp=S.gir(0,t-1); D_=gor((V[t-1]-Cp)@LU,vx,0); fg=gor(K1.astype('u1'),vx,0)>0; ic=(o.xx+vx>=0)&(o.xx+vx<=W-1); P=gor(Cp,vx,0); ac=fg&~K0&ic&(np.abs(cv2.blur((C-P)@LU,(3,3)))>2.55); ac[1::2]=0; ac[:,1::2]=0; y,x=np.nonzero(ac)
    if len(y)<8: return np.nan,np.nan,0
    vis=~fg&~K0&ic&(np.abs(P-C).max(2)<=.12*255); m=np.zeros((3,len(y)))
    for dx,dy,w_ in HAL:
        a,b=y+dy,x+dx; ok=(a>=0)&(a<H)&(b>=0)&(b<W); a,b=np.clip(a,0,H-1),np.clip(b,0,W-1); w=(ok&vis[a,b])*w_; d=D_[a,b]; m+=np.stack([w,w*d,w*d*d])
    sd=np.sqrt(np.maximum(m[2]/np.maximum(m[0],1e-4)-(m[1]/np.maximum(m[0],1e-4))**2,0)); return float(((1-ss(2,3,sd))*(m[0]>=2)).mean()),float(np.median(sd[m[0]>=2])) if (m[0]>=2).any() else np.nan,len(y)
for a in AD:
    V=np.memmap(f'{D}h/kk-{a}-S3.raw','u1','r').reshape(L,H,W,3).astype('f4'); T=[]
    for t in range(3,L):
        mv,ic,ek,band,hal,uz,x,q=S.geo(0,t)
        if band.sum()<=300 or hal.sum()<=150 or uz.sum()<=150: continue
        m=ek.astype('f4'); bl=lambda z:cv2.GaussianBlur((z@LU)*m,(0,0),4.)/np.maximum(cv2.GaussianBlur(m,(0,0),4.),.04); e=bl(V[t]-G(0,t)); g=S.gir(0,t); n=bl(V[t]-g); md=np.median(e[uz]); T.append(((e[band]-md)**2).mean()); p=pay(V,t)
        print(f"{a:5s} t{t} ton {T[-1]**.5:5.2f} ort {(e[band]-md).mean():+5.2f} | NR bandda {n[band].mean():+5.2f} uzakta {np.median(n[uz]):+5.2f} | denk pay %{100*p[0]:3.0f} ayrisma {p[1]:.2f} kod n={p[2]}")
    print(f"{a:5s} kask arkasi ton {np.mean(T)**.5:.3f}")
