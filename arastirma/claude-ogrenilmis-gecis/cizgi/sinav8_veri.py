"""sinav8_veri.py CIKTI [ad,..] : sekizinci sinavin Cronos yolundaki sahneleri (yesil leke). Hicbiri ayarda kullanilmadi. 640x384, 12 kare; titretme, gren, yumusatmasiz ornekleme, genisletilmis vektor.
i-cakim  : siva duvar, bir kare arayla iki simsek (4 ve 6), yuruyen kisi, kamera sabit
i-ates   : fayans duvar, sagda one uzanan koyu silah; turuncu namlu parlamasi 3, 6, 7, 10. karelerde
i-kapi   : 5. karede isik soner (x0,45) ve kapali kalir; lekeli duvar
i-siren  : kirmizi ve mavi isik uc karede bir yer degistirir
i-mesale : mesale titremesi, her karede farkli (+-%14), sicak renk
i-patlama: 4. karede x2,6, sonra bes karede soner; dokulu (kemer)
i-orman  : sallanan yaprak ustunde gezinen gunes lekeleri; koyu karakter
i-spot   : karanlikta kapali bir spot 5. karede yanar: yalniz yerel daire
i-duz    : olagan (isik sabit), iki renk boyali duvar
i-doku   : olagan (isik sabit), dokulu"""
import sys
src=open('/home/claude/renk/cronos_veri.py').read(); ns=src[src.index('import sys'):src.index("B={'c-duz'")]
TUM="['i-cakim','i-ates','i-kapi','i-siren','i-mesale','i-patlama','i-orman','i-spot','i-duz','i-doku']"
ns=ns.replace("TUM=['c-duz','c-doku','c-acik','c-koridor','c-fener']","TUM="+TUM).replace('default_rng(2077)','default_rng(9150823)').replace('GW,GH=W3+2400,H3+400','GW,GH=W3+3600,H3+500'); exec(ns)
def bulut(sy,sx): return cv2.resize(rg.normal(0,1,(sy,sx)).astype('f4'),(GW,GH),interpolation=cv2.INTER_CUBIC)
GX,GY=np.meshgrid(np.arange(GW,dtype='f4'),np.arange(GH,dtype='f4')); renk=lambda q,c:np.dstack([q*k for k in c]).astype('f4')
def yaprak():
    a=np.zeros((GH,GW,3),'f4'); a[:]=(22,30,17)
    for n,r,p in((2200,46,.5),(4600,30,.75),(5200,19,1.)):
        x,y,q,l,h=rg.uniform(0,GW,n),rg.uniform(0,GH,n),rg.uniform(0,180,n),rg.uniform(.6,1.3,n),rg.uniform(.6,1.3,n)
        for i in range(n): cv2.ellipse(a,(int(x[i]),int(y[i])),(int(r*l[i]),int(r*.36*h[i])),q[i],0,360,[float(z) for z in np.array((70,98,34))*p*rg.uniform(.6,1.5)*np.array((rg.uniform(.7,1.3),1,rg.uniform(.7,1.2)))],-1,cv2.LINE_AA)
    return a.clip(0,235)
fay=lambda:np.kron(rg.uniform(-8,8,(GH//210+1,GW//210+1)),np.ones((210,210)))[:GH,:GW].astype('f4')+np.where((np.arange(GW)%210<6)[None,:]|(np.arange(GH)%210<6)[:,None],-20,0)
ust=(GY<.5*GH+5*np.sin(GX/140)).astype('f4')
B={'i-cakim':lambda:renk(118+15*bulut(12,58)+1.4*ince,(1.,.98,.93)),'i-ates':lambda:renk(70+fay()+.7*ince,(.98,1.,1.03)),'i-kapi':lambda:renk(134+15*bulut(9,46)+1.*ince+.6*panel,(1.02,1.,.95)),'i-siren':lambda:renk(88+12*bulut(10,50)+1.1*ince,(1.,1.,1.)),
 'i-mesale':lambda:renk(76+13*bulut(9,48)+1.2*ince+.8*panel,(1.12,1.,.82)),'i-patlama':lambda:buyuk('kemer',4000)*.8,'i-orman':yaprak,'i-spot':lambda:renk(46+8*bulut(10,52)+.9*ince,(.95,1.,1.08)),
 'i-duz':lambda:(renk(150+7*bulut(8,40)+.7*ince,(1.,.98,.9))*ust[...,None]+renk(82+7*bulut(9,44)+.9*ince,(.85,1.,1.1))*(1-ust[...,None])),'i-doku':lambda:buyuk('kemer',3700)}
T={'i-cakim':('araba',.4),'i-ates':('motosiklet',.3),'i-kapi':('scooter',.45),'i-siren':('helmet',.4),'i-mesale':('araba',.4),'i-patlama':('motor',.45),'i-orman':('scooter',.3),'i-spot':('motosiklet',.35),'i-duz':('motor',.55),'i-doku':('helmet',.6)}
YOL={'i-cakim':[(0,0)]*12,'i-ates':[(0,0),(6,0),(13,1),(19,1),(23,0),(21,-1),(15,0),(9,0),(-4,0),(-12,1),(-18,0),(-14,0)],'i-kapi':[(0,0),(-8,0),(-17,1),(-25,1),(-30,0),(-27,-1),(-19,0),(-11,0),(-17,0),(-25,1),(-29,0),(-20,-1)],
 'i-siren':[(0,0),(5,0),(11,0),(17,1),(21,0),(19,0),(13,-1),(8,0),(14,0),(20,1),(23,0),(16,0)],'i-mesale':[(0,0),(9,0),(20,1),(30,1),(36,0),(33,-1),(23,0),(13,0),(20,0),(29,1),(34,0),(25,-1)],'i-patlama':[(0,0),(-6,0),(-13,0),(-20,1),(-24,1),(-21,0),(-15,-1),(-9,0),(-14,0),(-20,1),(-23,0),(-16,0)],
 'i-orman':[(0,0),(-5,0),(-12,1),(-18,1),(-22,0),(-20,-1),(-14,0),(-9,0),(-13,0),(-19,1),(-21,0),(-15,0)],'i-spot':[(0,0),(7,0),(15,0),(22,1),(27,0),(25,-1),(18,0),(11,0),(17,0),(24,1),(28,0),(20,0)],'i-duz':[(0,0),(-11,0),(-24,1),(-37,2),(-45,1),(-42,-1),(-30,-2),(-17,0),(-25,0),(-36,1),(-43,0),(-31,-1)],'i-doku':[(0,0),(8,0),(18,1),(27,1),(33,0),(30,-1),(21,0),(12,0),(19,0),(27,1),(32,0),(23,0)]}
MES=[1.,1.05,.93,1.1,.98,.88,1.02,1.14,1.,.9,1.07,.95]; PAT={4:2.6,5:2.15,6:1.75,7:1.4,8:1.15}; YUR=[0,10,14,18,23,26,23,18,13,10,17,24]; ATES=(3,6,7,10)
o=open(out,'wb'); K=open(out+'.kat','wb')
def genislet(mv,dep):
    e=dep.copy(); r=mv.copy()
    for j in(-1,0,1):
        for i in(-1,0,1):
            M=np.float32([[1,0,i],[0,1,j]]); d=cv2.warpAffine(dep,M,(W,H),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE); v=cv2.warpAffine(mv,M,(W,H),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE); y=d<e; e=np.where(y,d,e); r=np.where(y[...,None],v,r)
    return r
for a in ad:
    cx=780. if YOL[a][2][0]<0 else 300.; cy=60.; yx=165.; BA,FA=B[a](),(buyuk(T[a][0],2600)*T[a][1]).astype('f4')
    if a=='i-orman': SX,SY=[cv2.resize(rg.normal(0,1,(int(GH/170),int(GW/170))).astype('f4'),(GW,GH),interpolation=cv2.INTER_CUBIC) for _ in(0,1)]; GU=cv2.resize(rg.normal(0,1,(9,40)).astype('f4'),(GW,GH),interpolation=cv2.INTER_CUBIC)
    for t in range(L):
        vx,vy=YOL[a][t]; cx+=vx; cy+=vy; f=pen(BA,cx,cy); mv=np.zeros((H3,W3,2),'f4'); mv[...,0],mv[...,1]=(vx,vy) if t else (0,0); dep=np.full((H3,W3),.75,'f4'); kat=np.zeros((H3,W3),'u1')
        if a=='i-orman': q=8*np.sin(1.7*t+3*pen(SX,cx,cy)); p=5.5*np.sin(2.5*t+3*pen(SY,cx,cy)); f=cv2.remap(BA,(xx+cx*S+q*S).astype('f4'),(yy+cy*S+p*S).astype('f4'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT); f=f*(1+1.1*(1/(1+np.exp(-6*(pen(GU,cx+9*t,cy)-.5)))))[...,None]
        s,s0=1.4*np.sin(.9*t+.5),1.4*np.sin(.9*(t-1)+.5)
        if a=='i-cakim': yx+=YUR[t]; m=kisi(yx,205,135,.9*t)>0; g=pen(FA,300-yx,120); f[m]=g[m]; mv[m]=(-YUR[t],0) if t else 0; dep[m]=.3; kat[m]=1
        elif a=='i-ates': m=poli([(400,392),(436,250),(470,196),(498,190),(520,214),(560,300),(646,392)],[(470,200),(452,150),(462,146),(490,194)])>0; g=pen(FA,240,170-s); f[m]=g[m]; mv[m]=(0,-(s-s0)) if t else 0; dep[m]=.12; kat[m]=1
        else: m=omuz(300,262+s,150)>0; g=pen(FA,240,170-s); f[m]=g[m]; mv[m]=(0,-(s-s0)) if t else 0; dep[m]=.2; kat[m]=1
        if a=='i-cakim' and t in(4,6): f=f*np.float32((1.62,1.7,1.85))
        if a=='i-ates' and t in ATES: r=np.exp(-(((xx/S-452)/190)**2+((yy/S-140)/150)**2)); f=f*(1+np.float32((2.9,1.9,.8))*r[...,None])+np.float32((90,55,18))*r[...,None]**4
        if a=='i-kapi' and t>=5: f=f*.45
        if a=='i-siren': f=f*np.float32((1.45,.8,.75) if (t//3)%2==0 else (.75,.85,1.5))
        if a=='i-mesale': f=f*MES[t]
        if a=='i-patlama' and t in PAT: f=f*(1+(PAT[t]-1)*np.float32((1.1,1.,.85)))
        if a=='i-spot' and t>=5: r=((xx/S-(420-1.*sum(v[0] for v in YOL[a][5:t+1])))/150)**2+((yy/S-150)/110)**2; f=f*(1+2.6/(1+np.exp(9*(r-1))))[...,None]
        jx,jy=JIT[t%16]; ix=np.clip(np.floor((np.arange(W)+.5+jx)*S).astype(int),0,W3-1); iy=np.clip(np.floor((np.arange(H)+.5+jy)*S).astype(int),0,H3-1); q=lambda z:z[iy][:,ix]
        c=q(f); n=rg.normal(0,1,(H,W,1)).astype('f4')*(1.1+.008*c.mean(-1,keepdims=True)); c=np.rint((c+n).clip(0,255)).astype('u1'); p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); d=q(dep); o.write(p); o.write(p); o.write(genislet(q(mv).astype('f4'),d).astype('<f2').tobytes()); o.write(d.astype('<f4').tobytes()); K.write(q(kat).tobytes())
o.close(); K.close(); json.dump(dict(ad=ad,W=W,H=H,L=L,yol={a:YOL[a] for a in ad},jit=JIT[:L]),open(out+'.json','w')); print(ad)
