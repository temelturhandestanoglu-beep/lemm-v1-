"""hayalet_veri.py CIKTI [KUME] : figurlu / figursuz ESLI sahneler, Cronos yolu (titretme, gren, yumusatmasiz ornekleme, genisletilmis vektor, derinlik).
Her sahne iki kez yazilir: figurlu ve ayni kameranin, ayni grenin, figursuz hali. Ikisinin farki, figurun arkasinda biraktigi hayalettir.
h1: ayar kumesi. h2: sinav kumesi (kural donmadan puanlanmaz). h3: ikinci sinav kumesi, az dokulu zeminler (ON-KAYIT.md, Ek). h4: ucuncu, hayaletin ciktigi turden kivrimli zeminler (Ek 2). h5: dorduncu, duvar yerine hic kullanilmamis alti oyun resmi (Ek 6). h6: besinci, uc yeni resim ve uc yeni duz/kivrimli zemin (Ek 7).ESKI=1 ortami: eski oyun yolu (titretme ve genisletme yok, alan ortalamasi, az gren, derinlik verilmez)."""
import sys,os
EO=bool(os.environ.get("ESKI"))
KUME=sys.argv[2] if len(sys.argv)>2 else 'h1'; out=sys.argv[1]
src=open('/home/claude/renk/cronos_veri.py').read(); ns=src[src.index('import sys'):src.index("B={'c-duz'")]
ns=ns.replace("sys.argv[2].split(',') if len(sys.argv)>2 else TUM","TUM").replace('default_rng(2077)','default_rng(%d)'%{'h1':31415,'h2':27182,'h3':16180,'h4':14142,'h5':17320,'h6':22360}[KUME]).replace('GW,GH=W3+2400,H3+400','GW,GH=W3+4200,H3+500'); exec(ns)
GX,GY=np.meshgrid(np.arange(GW,dtype='f4'),np.arange(GH,dtype='f4')); bulut=lambda sy,sx: cv2.resize(rg.normal(0,1,(sy,sx)).astype('f4'),(GW,GH),interpolation=cv2.INTER_CUBIC); renk=lambda q,c:np.dstack([q*k for k in c]).astype('f4')
def agaclar(n,kal,koyu):   # sis icinde soluk dal ve parmaklik
    m=np.zeros((GH,GW),'f4')
    for _ in range(n):
        x=rg.uniform(0,GW); y=GH; a=rg.uniform(-.12,.12); g=rg.uniform(.5,1.)*kal
        for _ in range(9):
            x2=x+np.sin(a)*150; y2=y-np.cos(a)*150; cv2.line(m,(int(x),int(y)),(int(x2),int(y2)),float(1),max(int(g),1),cv2.LINE_AA)
            if rg.random()<.7: b=a+rg.uniform(-.9,.9); cv2.line(m,(int(x2),int(y2)),(int(x2+np.sin(b)*260),int(y2-np.cos(b)*260)),float(1),max(int(g*.45),1),cv2.LINE_AA)
            x,y,a,g=x2,y2,a+rg.uniform(-.25,.25),g*.86
    par=((np.abs(GY-.74*GH)<5)|(np.abs(GY-.86*GH)<5)|((GX%170<7)&(GY>.74*GH))).astype('f4')
    return cv2.GaussianBlur(np.maximum(m,par*.8),(0,0),1.6)*koyu
def sis(ust,alt,c,koyu): q=ust+(alt-ust)*(GY/GH)+7*bulut(4,14)+.5*ince; return renk(q-agaclar(26,34,koyu),c)
def kumas(t0,c,s): k=np.sin(GX/61.+2.2*bulut(5,30))*np.clip(1.3*bulut(4,22),-1,1); return renk(t0+s*k+4*bulut(9,40)+1.*ince,c)
def ic(t0,c):
    q=t0+9*bulut(8,40)+1.2*ince+.8*panel
    for _ in range(40): x,y,w,h=rg.integers(0,GW),rg.integers(int(.35*GH),GH),rg.integers(60,320),rg.integers(80,520); q[y:y+h,x:x+w]+=rg.uniform(-18,22)
    return renk(cv2.GaussianBlur(q,(0,0),1.1),c)
if KUME=='h1':
    B={'h-sis':sis(178,120,(1.12,.9,.84),30),'h-ic':ic(46,(1.05,1.,.92)),'h-kumas':kumas(128,(1.06,1.,.9),22),'h-duvar':duvar(82,(.98,1.,1.04),7,1.,.4)}
    T={'h-sis':('helmet',.42),'h-ic':('helmet',.6),'h-kumas':('motosiklet',.45),'h-duvar':('motor',.5)}
    YOL={'h-sis':[(0,0),(9,0),(21,1),(33,1),(38,0),(29,-1),(12,0),(-8,0),(-24,0),(-35,1),(-30,0),(-15,0)],'h-ic':[(0,0),(-6,0),(-13,0),(-19,1),(-22,0),(-18,0),(-11,-1),(-16,0),(-21,0),(-17,1),(-9,0),(-4,0)],
         'h-kumas':[(0,0),(2,0),(3,0),(2,0),(0,0),(-2,0),(-3,0),(-2,0),(0,0),(2,0),(3,0),(2,0)],'h-duvar':[(0,0),(18,0),(41,1),(57,1),(60,0),(48,-1),(27,0),(8,0),(-16,0),(-39,0),(-52,1),(-44,0)]}
    FY={'h-sis':[0,-3,-7,-10,-8,-3,4,8,10,7,2,-3],'h-ic':[0,2,4,5,4,2,0,-2,-4,-5,-3,-1],'h-kumas':[0,8,15,19,17,9,-2,-13,-19,-18,-11,-3],'h-duvar':[0,-5,-9,-8,-3,2,6,7,4,0,-4,-6]}
if KUME=='h2':   # sinav: kural donmadan agdan gecmez, puanlanmaz
    B={'g-kar':buyuk('kar',4200),'g-mermer':buyuk('mermer',4400)*.95,'g-sponza':buyuk('sponza',4200),'g-perde':kumas(92,(1.3,.72,.62),26),'g-gece':buyuk('neon',4200)*.9,'g-duz':duvar(118,(1.,1.,.99),3,.5,0.)}
    T={'g-kar':('alien',.8),'g-mermer':('araba2',1.1),'g-sponza':('gemi',.35),'g-perde':('lamba',.5),'g-gece':('bilimkurgu',.6),'g-duz':('tombraider',.7)}
    YOL={'g-kar':[(0,0),(0,0),(0,0),(3,0),(5,0),(4,0),(0,0),(0,0),(-2,0),(-4,0),(0,0),(0,0)],'g-mermer':[(0,0),(11,0),(24,0),(29,1),(17,0),(0,0),(0,0),(-9,0),(-21,0),(-14,0),(0,0),(0,0)],
         'g-sponza':[(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0)],'g-perde':[(0,0),(1,0),(3,0),(2,0),(0,0),(-1,0),(-3,0),(0,0),(0,0),(2,0),(1,0),(0,0)],
         'g-gece':[(0,0),(15,0),(31,1),(40,0),(26,-1),(9,0),(0,0),(-13,0),(-28,0),(-36,1),(-19,0),(0,0)],'g-duz':[(0,0),(0,0),(1,0),(0,0),(0,0),(2,0),(0,0),(0,0),(-1,0),(0,0),(0,0),(0,0)]}
    FY={'g-kar':[0,7,15,22,18,8,-4,-14,-21,-16,-7,3],'g-mermer':[0,-5,-9,-4,6,13,17,10,-3,-12,-15,-6],'g-sponza':[0,-9,-17,-20,-12,2,14,21,18,9,-1,-10],'g-perde':[0,5,11,16,19,12,3,-9,-17,-20,-13,-4],
        'g-gece':[0,-4,-8,-11,-6,3,9,12,8,1,-7,-10],'g-duz':[0,4,9,6,-2,-8,-11,-5,3,10,12,5]}
if KUME=='h3':   # ikinci sinav: hayaletin gorundugu turden az dokulu zeminler. Kaynaklarin hicbiri h1, h2'de yok
    B={'k-gok':renk(196-70*(GY/GH)+13*bulut(6,13)+4*bulut(14,60)+.3*ince,(.86,.97,1.14)),'k-beton':duvar(98,(1.02,1.,.95),5,.45,0.)+3*bulut(2,70)[...,None],'k-kum':kumas(150,(1.1,1.,.8),13),
       'k-koridor':ic(38,(.95,1.,1.07)),'k-pus':sis(152,98,(.9,1.,1.08),17),'k-boya':renk(np.where(GY<.52*GH,132,104)+5*bulut(5,30)+.6*ince,(1.08,1.,.88))}
    T={'k-gok':('scooter',.5),'k-beton':('witcher3',.7),'k-kum':('araba',.6),'k-koridor':('isinizleme',1.1),'k-pus':('satranc',.5),'k-boya':('kemer',.55)}
    YOL={'k-gok':[(0,0),(1,0),(2,0),(2,0),(1,0),(0,0),(-1,0),(-2,0),(-2,0),(-1,0),(0,0),(1,0)],'k-beton':[(0,0),(0,0),(0,0),(1,0),(2,0),(3,0),(3,0),(2,0),(0,0),(-1,0),(-2,0),(-2,0)],
         'k-kum':[(0,0),(-2,0),(-4,0),(-5,0),(-4,0),(-2,0),(0,0),(2,0),(4,0),(5,0),(3,0),(1,0)],'k-koridor':[(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0),(0,0)],
         'k-pus':[(0,0),(4,0),(8,0),(12,0),(14,0),(11,0),(6,0),(0,0),(-5,0),(-9,0),(-7,0),(-3,0)],'k-boya':[(0,0),(-3,0),(-7,0),(-10,0),(-8,0),(-4,0),(0,0),(4,0),(9,0),(11,0),(7,0),(2,0)]}
    FY={'k-gok':[0,6,13,18,15,7,-3,-12,-19,-16,-8,2],'k-beton':[0,-6,-12,-17,-19,-11,0,10,17,18,9,-3],'k-kum':[0,5,10,14,16,10,1,-8,-15,-17,-11,-2],
        'k-koridor':[0,8,14,20,16,6,-5,-15,-20,-14,-6,4],'k-pus':[0,-4,-8,-12,-14,-9,-1,7,13,14,8,0],'k-boya':[0,7,12,15,11,3,-6,-13,-16,-12,-4,5]}
if KUME=='h4':   # hayaletin ciktigi tur: kivrimli kumas, perde, kumul; yavas ya da duran kamera, onunde yana kayan figur
    kivrim=lambda t0,c,s,b: renk(t0+s*np.sin(GX/b+2.2*bulut(5,30))*np.clip(1.3*bulut(4,22),-1,1)+4*bulut(9,40)+1.*ince,c)
    B={'m-yesil':kivrim(112,(.82,1.05,.9),22,61.),'m-mavi':kivrim(88,(.85,.95,1.15),18,47.),'m-tugla':kivrim(120,(1.2,.9,.75),24,80.),'m-gri':kivrim(140,(1.,1.,1.02),16,55.),
       'm-koyu':kivrim(64,(1.05,1.,.92),14,61.),'m-hardal':kivrim(160,(1.1,.98,.7),26,70.)}
    T={'m-yesil':('fsr4',.55),'m-mavi':('gi_renk',.6),'m-tugla':('orman',.45),'m-gri':('tombgolge',.6),'m-koyu':('gi_yansima',1.),'m-hardal':('waw_renk',.5)}
    x_=lambda *q:[(i,0) for i in q]
    YOL={'m-yesil':x_(0,1,2,3,2,1,0,-1,-2,-2,-1,0),'m-mavi':x_(0,0,1,1,2,2,1,0,0,-1,-2,-1),'m-tugla':x_(0,-1,-3,-4,-3,-1,0,1,3,4,2,0),'m-gri':x_(*[0]*12),
         'm-koyu':x_(0,2,3,3,1,0,-2,-3,-3,-1,0,2),'m-hardal':x_(0,1,3,5,5,3,1,-1,-3,-5,-4,-2)}
    FY={'m-yesil':[0,7,13,17,14,6,-4,-12,-18,-15,-7,3],'m-mavi':[0,-5,-10,-15,-18,-12,-2,8,15,18,10,0],'m-tugla':[0,6,12,18,20,11,0,-9,-16,-19,-10,1],'m-gri':[0,8,16,19,13,4,-7,-15,-20,-13,-5,6],
        'm-koyu':[0,-7,-13,-16,-14,-6,4,12,17,14,7,-2],'m-hardal':[0,5,11,15,17,10,2,-8,-14,-17,-12,-3]}
if KUME=='h5':   # dorduncu sinav (Ek 6): arka plan olarak hicbir hayalet kumesinde kullanilmamis alti oyun resmi; biri koyu zeminde acik figur
    B={'r-witcher':buyuk('witcher3',4200),'r-orman':buyuk('orman',4800),'r-kemer':buyuk('kemer',4000),'r-uzay':buyuk('bilimkurgu',4200)*.8,'r-mezar':buyuk('tombraider',4200),'r-lamba':buyuk('lamba',4200)}
    T={'r-witcher':('helmet',.5),'r-orman':('neon',.9),'r-kemer':('motor',.45),'r-uzay':('mermer',1.),'r-mezar':('gi_renk',.6),'r-lamba':('kar',.35)}
    YOL={'r-witcher':[(0,0),(2,0),(3,0),(4,0),(3,0),(1,0),(0,0),(-2,0),(-3,0),(-2,0),(0,0),(1,0)],'r-orman':[(0,0)]*12,'r-kemer':[(0,0),(8,0),(17,0),(25,1),(28,0),(19,-1),(7,0),(-4,0),(-14,0),(-22,0),(-12,0),(-3,0)],
         'r-uzay':[(0,0),(0,0),(1,0),(1,0),(2,0),(1,0),(0,0),(0,0),(-1,0),(-2,0),(-1,0),(0,0)],'r-mezar':[(0,0),(-5,0),(-9,0),(-14,1),(-17,0),(-11,0),(-4,0),(3,0),(9,0),(15,0),(10,-1),(2,0)],'r-lamba':[(0,0),(0,0),(0,0),(0,0),(1,0),(3,0),(5,0),(5,0),(3,0),(1,0),(0,0),(0,0)]}
    FY={'r-witcher':[0,8,15,19,16,8,-3,-12,-19,-17,-8,2],'r-orman':[0,-7,-14,-19,-16,-7,5,13,20,17,8,-2],'r-kemer':[0,5,9,13,12,6,-2,-9,-14,-13,-6,3],
        'r-uzay':[0,9,16,18,12,3,-8,-16,-19,-12,-3,7],'r-mezar':[0,-4,-9,-13,-12,-5,4,11,14,12,5,-3],'r-lamba':[0,6,13,19,20,11,-1,-12,-20,-16,-6,5]}
if KUME=='h6':   # besinci sinav (Ek 7): uc yeni resim; parlak figurlu hizli donuste puslu duvar (kaskin arkasindaki ton burada bozulmustu), kivrimli ortu, duz boya
    B={'t-gemi':buyuk('gemi',4200),'t-isin':buyuk('isinizleme',4200),'t-pus':sis(128,150,(1.05,.95,.86),14),'t-savas':buyuk('waw_renk',4200),'t-ortu':kumas(104,(.9,.96,1.12),19),'t-boya':renk(150-34*(GX/GW)+4*bulut(5,26)+.7*ince,(1.02,1.,.93))}
    T={'t-gemi':('satranc',.6),'t-isin':('araba',.5),'t-pus':('motosiklet',.85),'t-savas':('scooter',.4),'t-ortu':('satranc',.9),'t-boya':('araba2',.45)}
    YOL={'t-gemi':[(0,0),(3,0),(7,0),(10,0),(9,0),(5,0),(0,0),(-4,0),(-8,0),(-9,0),(-5,0),(-1,0)],'t-isin':[(0,0),(0,0),(-2,0),(-4,0),(-5,0),(-4,0),(-1,0),(2,0),(4,0),(5,0),(3,0),(0,0)],
         't-pus':[(0,0),(8,0),(15,0),(22,0),(28,0),(30,0),(24,0),(15,0),(7,0),(0,0),(-9,0),(-18,0)],'t-savas':[(0,0),(6,0),(13,0),(20,1),(22,0),(16,-1),(8,0),(0,0),(-7,0),(-13,0),(-9,0),(-2,0)],
         't-ortu':[(0,0),(1,0),(2,0),(4,0),(5,0),(4,0),(2,0),(0,0),(-2,0),(-4,0),(-3,0),(-1,0)],'t-boya':[(0,0),(-4,0),(-9,0),(-13,0),(-11,0),(-6,0),(0,0),(5,0),(11,0),(14,0),(9,0),(3,0)]}
    FY={'t-gemi':[0,6,11,15,13,7,-2,-10,-15,-13,-6,1],'t-isin':[0,-7,-13,-17,-15,-8,3,12,18,16,8,-1],'t-pus':[0,0,1,2,2,1,0,-1,-2,-2,-1,0],'t-savas':[0,5,9,12,11,5,-3,-9,-13,-11,-5,2],
        't-ortu':[0,8,15,18,14,5,-6,-15,-19,-14,-5,4],'t-boya':[0,-5,-10,-14,-12,-5,4,11,15,13,6,-2]}
AD=list(B); PR=os.environ.get('PARCA',''); YAZ=AD if not PR else AD[:len(AD)//2] if PR=='a' else AD[len(AD)//2:]; A2=[x for a in YAZ for x in(a,a+'-bos')]   # PARCA=a|b: yalniz yarisi yazilir, cekilen rastgele sayilar ayni
o=open(out,'wb'); K=open(out+'.kat','wb'); TZ=open(out+'.temiz','wb')   # temiz: grensiz kare (yalniz olcum icin)
def genislet(mv,dep):
    e=dep.copy(); r=mv.copy()
    for j in(-1,0,1):
        for i in(-1,0,1):
            M=np.float32([[1,0,i],[0,1,j]]); d=cv2.warpAffine(dep,M,(W,H),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE); v=cv2.warpAffine(mv,M,(W,H),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE); b=d<e-1e-4; e[b]=d[b]; r[b]=v[b]
    return r
for a in AD:
    cx=800. if YOL[a][2][0]<0 else 420.; cx=min(cx,B[a].shape[1]/S-W-160) if a[0] in 'gr' else cx; cy=60.; fx=0.; FA=(buyuk(T[a][0],2600)*T[a][1]).astype('f4'); yaz=[[],[]]; kt=[[],[]]; tz=[[],[]]
    for t in range(L):
        vx,vy=YOL[a][t]; cx+=vx; cy+=vy; f=pen(B[a],cx,cy); mv=np.zeros((H3,W3,2),'f4'); mv[...,0],mv[...,1]=(vx,vy) if t else (0,0); dep=np.full((H3,W3),.75,'f4'); kat=np.zeros((H3,W3),'u1')
        s,s0=1.4*np.sin(.9*t+.5),1.4*np.sin(.9*(t-1)+.5); fx+=FY[a][t]; m=omuz(310+fx,262+s,150)>0; g=pen(FA,240-fx,170-s); f2=f.copy(); f2[m]=g[m]; mv2=mv.copy(); mv2[m]=(-FY[a][t],-(s-s0)) if t else 0; dep2=dep.copy(); dep2[m]=.2; kat2=kat.copy(); kat2[m]=1
        jx,jy=JIT[t%16]; ix=np.clip(np.floor((np.arange(W)+.5+jx)*S).astype(int),0,W3-1); iy=np.clip(np.floor((np.arange(H)+.5+jy)*S).astype(int),0,H3-1); q=lambda z:z[iy][:,ix]; gr=rg.normal(0,1,(H,W,1)).astype('f4')
        if EO: ix=np.arange(W)*S+1; iy=np.arange(H)*S+1; qk=lambda z:cv2.resize(z,(W,H),interpolation=cv2.INTER_AREA); q=lambda z:z[iy][:,ix]
        else: qk=q
        for u,(F_,M_,D_,K_) in enumerate(((f2,mv2,dep2,kat2),(f,mv,dep,kat))):
            c=qk(F_); tz[u].append(np.rint(c.clip(0,255)).astype('u1').tobytes()); c=np.rint((c+gr*(.6 if EO else 1.1+.008*c.mean(-1,keepdims=True))).clip(0,255)).astype('u1'); p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); d=q(D_); yaz[u].append(p+p+(q(M_).astype('f4') if EO else genislet(q(M_).astype('f4'),d)).astype('<f2').tobytes()+d.astype('<f4').tobytes()); kt[u].append(q(K_).tobytes())
    for u in((0,1) if a in YAZ else ()):
        for p in yaz[u]: o.write(p)
        for p in kt[u]: K.write(p)
        for p in tz[u]: TZ.write(p)
o.close(); K.close(); TZ.close(); json.dump(dict(ad=A2,W=W,H=H,L=L,yol={x:YOL[x.replace('-bos','')] for x in A2},jit=JIT[:L],iz=list(range(len(A2))),isik={}),open(out+'.json','w')); print(A2)
