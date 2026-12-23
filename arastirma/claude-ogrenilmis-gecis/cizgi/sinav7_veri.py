"""sinav7_veri.py CIKTI : yedinci sinavin Cronos yolundaki on sahnesi (10x12). Hicbiri kuralin ayarinda kullanilmadi.
Hepsinde titretme, her karede degisen gren, yumusatmasiz ornekleme ve UE gibi genisletilmis hareket vektoru var.
karanlik | lekeli | parlak | sis | boya (iki renk) | fayans | kemer (doku) | direk (yakin ince direkler, paralaks) | yuruyen (kamera sabit) | isik (iki karelik ani isik)"""
import sys
src=open('/home/claude/renk/cronos_veri.py').read(); ns=src[src.index('import sys'):src.index("B={'c-duz'")]
TUM="['g-karanlik','g-lekeli','g-parlak','g-sis','g-boya','g-fayans','g-kemer','g-direk','g-yuruyen','g-isik']"
ns=ns.replace("TUM=['c-duz','c-doku','c-acik','c-koridor','c-fener']","TUM="+TUM).replace('default_rng(2077)','default_rng(771203)').replace('GW,GH=W3+2400,H3+400','GW,GH=W3+4200,H3+500'); exec(ns)
def bulut(sy,sx): return cv2.resize(rg.normal(0,1,(sy,sx)).astype('f4'),(GW,GH),interpolation=cv2.INTER_CUBIC)
GX,GY=np.meshgrid(np.arange(GW,dtype='f4'),np.arange(GH,dtype='f4')); renk=lambda q,c:np.dstack([q*k for k in c]).astype('f4')
fay=np.kron(rg.uniform(-9,9,(GH//270+1,GW//270+1)),np.ones((270,270)))[:GH,:GW].astype('f4')+np.where((np.arange(GW)%270<8)[None,:]|(np.arange(GH)%270<8)[:,None],-24,0)
ust=(GY<.47*GH+4*np.sin(GX/160)).astype('f4')
B={'g-karanlik':lambda:renk(40+6*bulut(8,44)+.9*ince+.5*panel,(1.06,1.,.9)),'g-lekeli':lambda:renk(104+17*bulut(11,60)+1.2*ince,(1.,.99,.95)),'g-parlak':lambda:renk(198+10*bulut(8,40)+.6*ince+.7*panel,(1.,1.,.98)),
 'g-sis':lambda:renk(70+95*GY/GH+18*np.sin(GX/1500)+4*bulut(5,18),(.95,1.,1.07)),'g-boya':lambda:(renk(168+5*bulut(7,36)+.6*ince,(.93,1.03,.95))*ust[...,None]+renk(66+5*bulut(9,40)+.8*ince,(1.15,.95,.8))*(1-ust[...,None])),
 'g-fayans':lambda:renk(138+fay+.5*ince,(.97,1.,1.03)),'g-kemer':lambda:buyuk('kemer',4200),'g-direk':lambda:renk(96+9*bulut(8,38)+.9*ince,(1.02,1.,.96)),'g-yuruyen':lambda:renk(150+9*bulut(8,38)+.8*ince+.6*panel,(1.,.98,.93)),'g-isik':lambda:renk(92+8*bulut(9,46)+.9*ince+.5*panel,(.97,1.,1.04))}
T={'g-karanlik':('motosiklet',.45),'g-lekeli':('scooter',.55),'g-parlak':('helmet',.6),'g-sis':('motor',.6),'g-boya':('araba',.6),'g-fayans':('helmet',.7),'g-kemer':('motosiklet',.6),'g-direk':('scooter',.4),'g-yuruyen':('araba2',.5),'g-isik':('motor',.55)}
FIG=lambda k:(buyuk(T[k][0],2600)*T[k][1]).astype('f4')
YOL={'g-karanlik':[(0,0),(14,0),(32,0),(51,1),(63,1),(66,0),(55,-1),(37,-1),(18,0),(-9,0),(-30,1),(-49,0)],'g-lekeli':[(0,0),(-21,0),(-43,1),(-60,1),(-67,0),(-59,-1),(-44,0),(-26,0),(-10,0),(17,-1),(38,0),(56,1)],
 'g-parlak':[(0,0),(17,0),(37,1),(54,2),(66,1),(69,0),(58,-1),(40,-2),(21,-1),(4,0),(-26,0),(-52,1)],'g-sis':[(0,0),(7,0),(13,1),(20,2),(29,2),(36,1),(41,0),(33,-1),(22,-2),(12,-1),(5,0),(-8,0)],
 'g-boya':[(0,0),(-15,0),(-31,2),(-46,3),(-55,2),(-52,0),(-39,-2),(-24,-3),(-12,-1),(9,0),(27,1),(45,1)],'g-fayans':[(0,0),(9,0),(19,1),(31,1),(42,0),(45,-1),(34,-1),(22,0),(13,0),(24,1),(35,1),(41,0)],
 'g-kemer':[(0,0),(-9,0),(-20,1),(-33,1),(-44,0),(-48,-1),(-37,-1),(-23,0),(-11,0),(8,0),(23,1),(38,1)],'g-direk':[(0,0),(8,0),(17,0),(27,1),(34,1),(30,0),(21,-1),(12,0),(19,0),(28,1),(33,0),(22,-1)],
 'g-yuruyen':[(0,0)]*12,'g-isik':[(0,0),(11,0),(24,1),(36,1),(43,0),(40,-1),(29,-1),(18,0),(26,0),(37,1),(42,0),(31,-1)]}
YUR=[0,9,13,17,22,26,24,19,14,11,18,25]; ISIK={5:1.55,6:1.4}
o=open(out,'wb'); K=open(out+'.kat','wb')
def genislet(mv,dep):
    e=dep.copy(); r=mv.copy()
    for j in(-1,0,1):
        for i in(-1,0,1):
            M=np.float32([[1,0,i],[0,1,j]]); d=cv2.warpAffine(dep,M,(W,H),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE); v=cv2.warpAffine(mv,M,(W,H),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE); b=d<e-1e-4; e[b]=d[b]; r[b]=v[b]
    return r
for a in ad:
    cx=760. if YOL[a][2][0]<0 else 300.; cy=60.; yx=170.
    BA,FA,FD=B[a](),FIG(a),FIG('g-fayans') if a=='g-direk' else None
    for t in range(L):
        vx,vy=YOL[a][t]; cx+=vx; cy+=vy; f=pen(BA,cx,cy); mv=np.zeros((H3,W3,2),'f4'); mv[...,0],mv[...,1]=(vx,vy) if t else (0,0); dep=np.full((H3,W3),.75,'f4'); kat=np.zeros((H3,W3),'u1')
        s,s0=1.4*np.sin(.9*t+.5),1.4*np.sin(.9*(t-1)+.5)
        if a=='g-direk':                                   # uc ince direk: kamerayla 1,6 kat hizli kayar
            for x0,g in((120,9),(395,6),(560,12)):
                x=(x0-1.6*(cx-300.))%760-60; m=poli([(x,-5),(x+g,-5),(x+g+3,H+5),(x+3,H+5)])>0; q=pen(FD,300,120)*.7; f[m]=q[m]; mv[m]=(1.6*vx,0) if t else 0; dep[m]=.4; kat[m]=2
        if a=='g-yuruyen':
            yx+=YUR[t]; m=kisi(yx,205,135,.9*t)>0; g=pen(FA,300-yx,120); f[m]=g[m]; mv[m]=(-YUR[t],0) if t else 0; dep[m]=.3; kat[m]=1
        else: m=omuz(300,262+s,150)>0; g=pen(FA,240,170-s); f[m]=g[m]; mv[m]=(0,-(s-s0)) if t else 0; dep[m]=.2; kat[m]=1
        if a=='g-isik' and t in ISIK: f=f*ISIK[t]
        jx,jy=JIT[t%16]; ix=np.clip(np.floor((np.arange(W)+.5+jx)*S).astype(int),0,W3-1); iy=np.clip(np.floor((np.arange(H)+.5+jy)*S).astype(int),0,H3-1); q=lambda z:z[iy][:,ix]
        c=q(f); n=rg.normal(0,1,(H,W,1)).astype('f4')*(1.1+.008*c.mean(-1,keepdims=True)); c=np.rint((c+n).clip(0,255)).astype('u1'); p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); d=q(dep); o.write(p); o.write(p); o.write(genislet(q(mv).astype('f4'),d).astype('<f2').tobytes()); o.write(d.astype('<f4').tobytes()); K.write(q(kat).tobytes())
o.close(); K.close(); json.dump(dict(ad=ad,W=W,H=H,L=L,yol={a:YOL[a] for a in ad},jit=JIT[:L],iz=[i for i,a in enumerate(ad) if a!='g-direk'],isik={str(ad.index('g-isik')):[5,6,7]} if 'g-isik' in ad else {}),open(out+'.json','w')); print(ad)
