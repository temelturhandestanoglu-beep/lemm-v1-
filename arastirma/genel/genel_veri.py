"""genel_veri.py CIKTI [ad,..] : genel sinav (24 Aralik, 16:10), Cronos yolu, 6x12. Hicbiri daha once kullanilmadi: yeni tohum, duvar, figur ve kamera yollari.
Titretme, her karede degisen gren, yumusatmasiz ornekleme, genisletilmis hareket vektoru.
v-tunel (karanlik, arkadan kayan parlak lambalar) | v-yagmur (vektoru olmayan yagmur cizgileri) | v-cit (onde kameradan hizli kayan ince direkler) | v-silah (birinci sahis silah, karede 60 piksel) | v-merdiven (dikey kamera, yatay basamaklar) | v-kesisen (ters yonde kosan iki kisi)"""
import sys
src=open('/home/claude/renk/cronos_veri.py').read(); ns=src[src.index('import sys'):src.index("B={'c-duz'")]
TUM="['v-tunel','v-yagmur','v-cit','v-silah','v-merdiven','v-kesisen']"
ns=ns.replace("TUM=['c-duz','c-doku','c-acik','c-koridor','c-fener']","TUM="+TUM).replace('default_rng(2077)','default_rng(24121610)').replace('GW,GH=W3+2400,H3+400','GW,GH=W3+4600,H3+1000'); exec(ns)
def bulut(sy,sx): return cv2.resize(rg.normal(0,1,(sy,sx)).astype('f4'),(GW,GH),interpolation=cv2.INTER_CUBIC)
GX,GY=np.meshgrid(np.arange(GW,dtype='f4'),np.arange(GH,dtype='f4')); renk=lambda q,c:np.dstack([q*k for k in c]).astype('f4')
serit=np.abs((GX%1330)-60); lamba=(150*(serit<33)+46*np.exp(-(serit/115.)**2)).astype('f4'); basamak=np.where((GY%168)<84,27,-22).astype('f4')+np.where((GY%84)<5,-20,0).astype('f4')
B={'v-tunel':lambda:renk(35+6*bulut(9,46)+.8*ince,(.94,1.,1.1))+renk(lamba,(1.,.97,.86)),'v-yagmur':lambda:renk(86+10*bulut(8,42)+1.*ince,(.9,1.,1.12)),'v-cit':lambda:renk(119+9*bulut(7,38)+.9*ince,(1.,1.03,.9)),
 'v-silah':lambda:renk(131+13*bulut(9,50)+1.1*ince+.6*panel,(1.08,1.,.87)),'v-merdiven':lambda:renk(118+basamak+5*bulut(10,40)+.9*ince,(1.02,1.,.95)),'v-kesisen':lambda:renk(96+12*bulut(9,46)+.9*ince,(.95,1.02,1.04))}
T={'v-tunel':('motor',.42),'v-yagmur':('araba',.5),'v-cit':('helmet',.45),'v-silah':('scooter',.55),'v-merdiven':('motosiklet',.42),'v-kesisen':('araba2',.5)}
FIG=lambda k:(buyuk(T[k][0],2600)*T[k][1]).astype('f4')
YOL={'v-tunel':[(0,0),(14,0),(31,0),(47,1),(55,0),(49,-1),(34,0),(18,0),(-9,0),(-28,0),(-45,1),(-52,0)],'v-yagmur':[(0,0),(-8,0),(-17,1),(-29,0),(-38,0),(-42,-1),(-36,0),(-25,0),(-13,1),(-22,0),(-33,0),(-40,0)],
 'v-cit':[(0,0),(6,0),(13,0),(21,0),(28,1),(32,0),(30,0),(24,-1),(15,0),(9,0),(-12,0),(-26,0)],'v-silah':[(0,0),(-24,0),(-49,1),(-62,2),(-57,0),(-30,-1),(21,-1),(48,0),(60,1),(51,0),(27,-1),(-19,0)],
 'v-merdiven':[(0,0),(2,7),(3,16),(4,25),(3,30),(1,26),(-2,15),(-4,-9),(-5,-22),(-4,-29),(-2,-24),(0,-13)],'v-kesisen':[(0,0),(3,0),(5,0),(4,0),(2,0),(-2,0),(-5,0),(-6,0),(-4,0),(-1,0),(3,0),(6,0)]}
YUR=[0,15,22,30,35,33,27,20,18,26,32,36]; ISIK={}
o=open(out,'wb'); K=open(out+'.kat','wb')
def genislet(mv,dep):
    e=dep.copy(); r=mv.copy()
    for j in(-1,0,1):
        for i in(-1,0,1):
            M=np.float32([[1,0,i],[0,1,j]]); d=cv2.warpAffine(dep,M,(W,H),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE); v=cv2.warpAffine(mv,M,(W,H),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE); b=d<e-1e-4; e[b]=d[b]; r[b]=v[b]
    return r
for a in ad:
    cx=900. if YOL[a][2][0]<0 else 420.; cy=90. if a!='v-merdiven' else 60.; yx=170.
    BA,FA,FD=B[a](),FIG(a),FIG('v-cit') if a=='v-cit' else FIG('v-tunel') if a=='v-kesisen' else None
    for t in range(L):
        vx,vy=YOL[a][t]; cx+=vx; cy+=vy; f=pen(BA,cx,cy); mv=np.zeros((H3,W3,2),'f4'); mv[...,0],mv[...,1]=(vx,vy) if t else (0,0); dep=np.full((H3,W3),.75,'f4'); kat=np.zeros((H3,W3),'u1')
        s,s0=1.4*np.sin(.9*t+.5),1.4*np.sin(.9*(t-1)+.5)
        if a=='v-cit':                                 # uc ince direk: kamerayla 1,6 kat hizli kayar
            for x0,g in((120,9),(395,6),(560,12)):
                x=(x0-1.6*(cx-300.))%760-60; m=poli([(x,-5),(x+g,-5),(x+g+3,H+5),(x+3,H+5)])>0; q=pen(FD,300,120)*.7; f[m]=q[m]; mv[m]=(1.6*vx,0) if t else 0; dep[m]=.4; kat[m]=2
        if a=='v-kesisen':
            zv=-.9*YUR[t]; zx=560-.9*(yx+YUR[t]-170.); m=kisi(zx,215,120,1.3-.9*t)>0; g=pen(FD,900-zx,90)*1.25; f[m]=g[m]; mv[m]=(-zv,0) if t else 0; dep[m]=.45; kat[m]=1
        if a=='v-kesisen':
            yx+=YUR[t]; m=kisi(yx,205,135,.9*t)>0; g=pen(FA,300-yx,120); f[m]=g[m]; mv[m]=(-YUR[t],0) if t else 0; dep[m]=.3; kat[m]=1
        elif a=='v-silah': m=poli([(300,400),(352,300+2*s),(402,262+2*s),(470,256+2*s),(548,300+2*s),(650,372),(650,400)],[(384,300+2*s),(356,214+2*s),(372,208+2*s),(420,290+2*s)])>0; g=pen(FA,230,150-2*s); f[m]=g[m]; mv[m]=(0,-2*(s-s0)) if t else 0; dep[m]=.12; kat[m]=1
        else: m=omuz(300 if a!='v-merdiven' else 330,262+s,150)>0; g=pen(FA,260,150-s); f[m]=g[m]; mv[m]=(0,-(s-s0)) if t else 0; dep[m]=.2; kat[m]=1
        if a=='v-yagmur':                              # vektorsuz: her karede baska yerde ince, yari saydam cizgiler
            z=np.zeros((H3,W3),'f4')
            for x0,y0,b in zip(rg.uniform(0,W3,230),rg.uniform(-60,H3,230),rg.uniform(50,130,230)): cv2.line(z,(int(x0),int(y0)),(int(x0-.12*b),int(y0+b)),1.,2)
            f=f+z[...,None]*np.float32((40,44,50))
        
        jx,jy=JIT[t%16]; ix=np.clip(np.floor((np.arange(W)+.5+jx)*S).astype(int),0,W3-1); iy=np.clip(np.floor((np.arange(H)+.5+jy)*S).astype(int),0,H3-1); q=lambda z:z[iy][:,ix]
        c=q(f); n=rg.normal(0,1,(H,W,1)).astype('f4')*(1.1+.008*c.mean(-1,keepdims=True)); c=np.rint((c+n).clip(0,255)).astype('u1'); p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); d=q(dep); o.write(p); o.write(p); o.write(genislet(q(mv).astype('f4'),d).astype('<f2').tobytes()); o.write(d.astype('<f4').tobytes()); K.write(q(kat).tobytes())
o.close(); K.close(); json.dump(dict(ad=ad,W=W,H=H,L=L,yol={a:YOL[a] for a in ad},jit=JIT[:L],iz=list(range(len(ad))),isik={}),open(out+'.json','w')); print(ad)
