"""nerede.py KUME ADAY KAPALI G : secenegin actigi sahnede iz nerede yukseldi, orada cevrenin kacta kaci denk (urunun kurali: 4 pikselde bir soru, 128x128 bolge, cadir agirlik)."""
import sys,json,runpy,numpy as np,cv2; sys.path.insert(0,'/home/claude/hayalet/iz2')
km,ad,kp,g=sys.argv[1:5]; sys.argv=['sinav_h2.py',km,ad]; m=runpy.run_path('sinav_h2.py',run_name='olcum'); from halka import *
J,W,H,L,B,K=yukle(km); LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4'); ss=lambda a,b,x:(lambda q:q*q*(3-2*q))(np.clip((x-a)/(b-a),0,1)); AD=J['ad']
gor=lambda z,vx,vy,b=0:cv2.remap(z,xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=b); k5=np.ones((5,5),'u1')
def harita(l,ic,dis):
    b=lambda z,q=3.:cv2.GaussianBlur(z.astype('f4'),(0,0),q); wi,wo=b(ic),b(dis); e=(wi>.25)&(wo>.25); s=np.where(e,b(l*ic)/np.maximum(wi,1e-3)-b(l*dis)/np.maximum(wo,1e-3),0); w=b(e,12.); return np.where(e,np.abs(b(s,12.)/np.maximum(w,1e-3)),np.nan)
def paylar(O,i,t):   # her pikselde urunun gorecegi pay
    ken=np.zeros((H,W),bool); ken[8:-8,8:-8]=1; ic=ken
    vx,vy=J['yol'][AD[i]][t]; Cp=np.asarray(B[i,t-1,0]).reshape(H,W,4)[...,:3].astype('f4'); C=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4'); D=gor((O[i,t-1].astype('f4')-Cp)@LU,vx,vy); fg=gor((K[i,t-1]>0).astype('u1'),vx,vy)>0; fig=K[i,t]>0
    P=gor(Cp,vx,vy); c,p,s=C/255,P/255,Cp/255; bl=lambda z:cv2.blur(z@LU,(3,3)); l,pm,yr=bl(c),bl(p),bl(s); em,es=np.abs(l-pm),np.abs(l-yr); st=ss(0,.03,em-es); e=np.abs(c-(p*(1-st[...,None])+s*st[...,None])).max(2); ed=(cv2.dilate(c,np.ones((3,3)))-cv2.erode(c,np.ones((3,3)))).max(2)
    looks=1-np.maximum(ss(.025,.10,np.minimum(es,em)),ss(.04,.15,e-.18*ed)); ac=fg&~fig&ic&(np.abs(l-pm)>.01)&((looks<1)|(st>0)); q4=ac.copy(); q4[1::2]=0; q4[:,1::2]=0; y,x=np.nonzero(q4)
    if len(y)<8: return ac,np.zeros((H,W),'f4'),0
    vis=~fg&~fig&ic&(np.abs(P-C).max(2)<=.12*255); mm=np.zeros((3,len(y)),'f8')
    for dx,dy,w_ in HAL:
        a,b=y+dy,x+dx; ok=(a>=0)&(a<H)&(b>=0)&(b<W); a,b=np.clip(a,0,H-1),np.clip(b,0,W-1); w=(ok&vis[a,b])*w_; d=D[a,b]; mm+=np.stack([w,w*d,w*d*d])
    sd=np.sqrt(np.maximum(mm[2]/np.maximum(mm[0],1e-4)-(mm[1]/np.maximum(mm[0],1e-4))**2,0)); ev=(1-ss(2,3,sd))*(mm[0]>=2)
    gx,gy=(W+127)//128,(H+127)//128; n=np.zeros((2,gy,gx)); np.add.at(n[0],(y//128,x//128),ev); np.add.at(n[1],(y//128,x//128),1.)
    ax,ay=(xx+.5)/128-.5,(yy+.5)/128-.5; T=np.zeros((2,H,W)); fx,fy=np.floor(ax).astype(int),np.floor(ay).astype(int)
    for ry in range(-1,3):
        for rx in range(-1,3):
            ux,uy=fx+rx,fy+ry; dd=np.maximum(0,1-np.abs(ax-ux)/CAP)*np.maximum(0,1-np.abs(ay-uy)/CAP); ok=(ux>=0)&(ux<gx)&(uy>=0)&(uy<gy); T+=np.where(ok,dd*n[:,np.clip(uy,0,gy-1),np.clip(ux,0,gx-1)],0)
    return ac,(T[0]/np.maximum(T[1],1e-6)).astype('f4'),len(y)
CAP=2.0   # (urunun cadiri: iki bolge)
for i in range(0,len(AD),2):
    A,Z=[np.memmap(f'/dev/shm/h/{km}-{a}-S{g}.raw','u1','r').reshape(-1,L,H,W,3) for a in (ad,kp)]; Y=m['yaslar'](i); ken=np.zeros((H,W),bool); ken[8:-8,8:-8]=1; top=[0,0,0]; print(f'--- {AD[i]} {g},00'); PS=[]
    for t in range(1,L):
        ac,pay,n=paylar(A,i,t); fark=np.abs(A[i,t].astype('i2')-Z[i,t].astype('i2')).max(); q=pay[ac]; PS.append((ac,pay))
        satir=f'kare {t:2d} sorulan {4*n:6d} pay %10/50/90: '+('  -' if n==0 else '/'.join(f'{100*r:.0f}' for r in np.percentile(q,[10,50,90])))+f'  >55 {100*(q>.55).mean() if n else 0:4.0f}  >65 {100*(q>.65).mean() if n else 0:4.0f}  >75 {100*(q>.75).mean() if n else 0:4.0f}  >85 {100*(q>.85).mean() if n else 0:4.0f}  en buyuk fark {fark}'
        if t>=3:
            la,lz=[(O[i,t].astype('f4')-O[i+1,t].astype('f4'))@LU for O in (A,Z)]; f5=cv2.dilate((K[i,t]>0).astype('u1'),k5)>0
            for qy in (1,2,3):
                ic,dis=(Y[t]==qy)&~f5&ken,(Y[t]>qy)&~f5&ken
                if ic.sum()<60: continue
                sa,sz=harita(la,ic,dis),harita(lz,ic,dis); e=~np.isnan(sa); up=(sa>2)&~(sz>2)&e; dn=~(sa>2)&(sz>2)&e; top[0]+=int(e.sum()); top[1]+=int(up.sum()); top[2]+=int(dn.sum())
                if up.sum()+dn.sum(): a2,p2=PS[t-qy] if t-qy>=0 else PS[0]; cy,cx=np.nonzero(up if up.sum()>=dn.sum() else dn); satir+=f'\n      yas {qy}: cizgi {int(e.sum()):5d} yeni>2: {int(up.sum()):4d} inen: {int(dn.sum()):4d}  basamak {np.nanmean(sz):.2f}->{np.nanmean(sa):.2f}  yer x {int(cx.min())}-{int(cx.max())} y {int(cy.min())}-{int(cy.max())}  acildigi karede pay ort %{100*float(p2[cy,cx].mean()):.0f}  zemin {float((np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3]@LU)[cy,cx].mean()):.0f}'
        print(satir)
    print(f'    toplam cizgi {top[0]} yeni {top[1]} (%{100*top[1]/max(top[0],1):.2f}) inen {top[2]} (%{100*top[2]/max(top[0],1):.2f})')
