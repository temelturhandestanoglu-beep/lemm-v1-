"""sinav9_veri.py CIKTI [ad,..] : son sinavin (24 Aralik) Cronos yolu, 6x12. Hicbiri daha once kullanilmadi: yeni tohum, yeni duvar ve figur, yeni kamera yollari.
Titretme, her karede degisen gren, yumusatmasiz ornekleme, genisletilmis hareket vektoru.
k-pas (koyu, lekeli) | k-seramik (kucuk fayans) | k-gece (cok karanlik) | k-beyaz (parlak, yumusak golge) | k-kosan (kamera sabit, kosan kisi) | k-geri (kamera birden tersine doner), iki karelik isik"""
import sys
src=open('/home/claude/renk/cronos_veri.py').read(); ns=src[src.index('import sys'):src.index("B={'c-duz'")]
TUM="['k-pas','k-seramik','k-gece','k-beyaz','k-kosan','k-geri']"
ns=ns.replace("TUM=['c-duz','c-doku','c-acik','c-koridor','c-fener']","TUM="+TUM).replace('default_rng(2077)','default_rng(24122026)').replace('GW,GH=W3+2400,H3+400','GW,GH=W3+4200,H3+500'); exec(ns)
def bulut(sy,sx): return cv2.resize(rg.normal(0,1,(sy,sx)).astype('f4'),(GW,GH),interpolation=cv2.INTER_CUBIC)
GX,GY=np.meshgrid(np.arange(GW,dtype='f4'),np.arange(GH,dtype='f4')); renk=lambda q,c:np.dstack([q*k for k in c]).astype('f4')
fay=np.kron(rg.uniform(-7,7,(GH//156+1,GW//156+1)),np.ones((156,156)))[:GH,:GW].astype('f4')+np.where((np.arange(GW)%156<5)[None,:]|(np.arange(GH)%156<5)[:,None],-19,0)
ust=(GY<.47*GH+4*np.sin(GX/160)).astype('f4')
B={'k-pas':lambda:renk(62+14*bulut(12,64)+1.3*ince,(1.16,.97,.8)),'k-seramik':lambda:renk(120+fay+.6*ince,(.95,1.02,1.03)),'k-gece':lambda:renk(21+4*bulut(9,50)+.6*ince+.3*panel,(.92,1.,1.12)),
 'k-beyaz':lambda:renk(212+9*np.sin(GX/900)+6*bulut(6,28)+.5*ince,(1.,.99,.97)),'k-kosan':lambda:renk(108+11*bulut(10,48)+.9*ince,(1.05,1.,.9)),'k-geri':lambda:renk(134+10*bulut(9,42)+.8*ince+.7*panel,(.96,1.,1.02))}
T={'k-pas':('araba2',.5),'k-seramik':('scooter',.5),'k-gece':('helmet',.35),'k-beyaz':('motor',.5),'k-kosan':('motosiklet',.5),'k-geri':('araba',.45)}
FIG=lambda k:(buyuk(T[k][0],2600)*T[k][1]).astype('f4')
YOL={'k-pas':[(0,0),(-12,0),(-27,1),(-41,1),(-50,0),(-46,-1),(-33,-1),(-19,0),(-8,0),(13,0),(29,1),(44,1)],'k-seramik':[(0,0),(7,0),(16,0),(26,1),(35,1),(39,0),(31,-1),(20,0),(10,0),(19,1),(30,1),(37,0)],
 'k-gece':[(0,0),(18,0),(39,1),(56,1),(61,0),(52,-1),(35,-1),(17,0),(-11,0),(-34,1),(-53,1),(-58,0)],'k-beyaz':[(0,0),(-10,0),(-23,1),(-35,2),(-43,1),(-40,0),(-28,-2),(-15,-1),(6,0),(21,1),(37,1),(48,0)],
 'k-kosan':[(0,0)]*12,'k-geri':[(0,0),(22,0),(46,1),(64,0),(-58,-1),(-41,0),(-20,0),(12,0),(33,1),(-37,0),(-24,-1),(9,0)]}
YUR=[0,12,19,27,33,36,31,24,17,21,29,34]; ISIK={8:1.5,9:1.35}
o=open(out,'wb'); K=open(out+'.kat','wb')
def genislet(mv,dep):
    e=dep.copy(); r=mv.copy()
    for j in(-1,0,1):
        for i in(-1,0,1):
            M=np.float32([[1,0,i],[0,1,j]]); d=cv2.warpAffine(dep,M,(W,H),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE); v=cv2.warpAffine(mv,M,(W,H),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE); b=d<e-1e-4; e[b]=d[b]; r[b]=v[b]
    return r
for a in ad:
    cx=820. if YOL[a][2][0]<0 else 420.; cy=60.; yx=170.
    BA,FA,FD=B[a](),FIG(a),FIG('k-seramik') if a=='yok' else None
    for t in range(L):
        vx,vy=YOL[a][t]; cx+=vx; cy+=vy; f=pen(BA,cx,cy); mv=np.zeros((H3,W3,2),'f4'); mv[...,0],mv[...,1]=(vx,vy) if t else (0,0); dep=np.full((H3,W3),.75,'f4'); kat=np.zeros((H3,W3),'u1')
        s,s0=1.4*np.sin(.9*t+.5),1.4*np.sin(.9*(t-1)+.5)
        if a=='yok':                                   # uc ince direk: kamerayla 1,6 kat hizli kayar
            for x0,g in((120,9),(395,6),(560,12)):
                x=(x0-1.6*(cx-300.))%760-60; m=poli([(x,-5),(x+g,-5),(x+g+3,H+5),(x+3,H+5)])>0; q=pen(FD,300,120)*.7; f[m]=q[m]; mv[m]=(1.6*vx,0) if t else 0; dep[m]=.4; kat[m]=2
        if a=='k-kosan':
            yx+=YUR[t]; m=kisi(yx,205,135,.9*t)>0; g=pen(FA,300-yx,120); f[m]=g[m]; mv[m]=(-YUR[t],0) if t else 0; dep[m]=.3; kat[m]=1
        else: m=omuz(300,262+s,150)>0; g=pen(FA,240,170-s); f[m]=g[m]; mv[m]=(0,-(s-s0)) if t else 0; dep[m]=.2; kat[m]=1
        if a=='k-geri' and t in ISIK: f=f*ISIK[t]
        jx,jy=JIT[t%16]; ix=np.clip(np.floor((np.arange(W)+.5+jx)*S).astype(int),0,W3-1); iy=np.clip(np.floor((np.arange(H)+.5+jy)*S).astype(int),0,H3-1); q=lambda z:z[iy][:,ix]
        c=q(f); n=rg.normal(0,1,(H,W,1)).astype('f4')*(1.1+.008*c.mean(-1,keepdims=True)); c=np.rint((c+n).clip(0,255)).astype('u1'); p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); d=q(dep); o.write(p); o.write(p); o.write(genislet(q(mv).astype('f4'),d).astype('<f2').tobytes()); o.write(d.astype('<f4').tobytes()); K.write(q(kat).tobytes())
o.close(); K.close(); json.dump(dict(ad=ad,W=W,H=H,L=L,yol={a:YOL[a] for a in ad},jit=JIT[:L],iz=list(range(len(ad))),isik={str(ad.index('k-geri')):[8,9,10]} if 'k-geri' in ad else {}),open(out+'.json','w')); print(ad)
