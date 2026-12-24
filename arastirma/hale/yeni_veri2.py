"""sinav9_veri2.py CIKTI [ad,..] : son sinavin eski oyun yolu (8 bit SDR, derinlik yok, titretme yok, az gren), 4x10. Hicbiri daha once kullanilmadi.
m-beton | m-tahta (cizilmis kalas) | m-siper (elde silah, hizli donus) | m-kosan (kamera sabit, kosan kisi)"""
import sys
src=open('/home/claude/renk/cronos_veri.py').read(); ns=src[src.index('import sys'):src.index("B={'c-duz'")]
ns=ns.replace("TUM=['c-duz','c-doku','c-acik','c-koridor','c-fener']","TUM=['p-serit','p-kar','p-gece','p-boya']").replace('default_rng(2077)','default_rng(24121452)').replace('GW,GH=W3+2400,H3+400','GW,GH=W3+3000,H3+400').replace('W,H,L,S=640,384,12,3','W,H,L,S=640,384,6,3'); exec(ns)
def bulut(sy,sx): return cv2.resize(rg.normal(0,1,(sy,sx)).astype('f4'),(GW,GH),interpolation=cv2.INTER_CUBIC)
renk=lambda q,c:np.dstack([q*k for k in c]).astype('f4'); GX,GY=np.meshgrid(np.arange(GW,dtype='f4'),np.arange(GH,dtype='f4')); ust=(GY<.5*GH).astype('f4')
def tahta():
    q=np.zeros((GH,GW),'f4'); y=0
    while y<GH: h=int(rg.uniform(70,120)); q[y:y+h]=rg.uniform(-13,13)+5*np.sin(GX[y:y+h]/rg.uniform(260,520)+rg.uniform(0,6)); q[y:y+6]=-28; y+=h
    return q
seritler=(120+62*np.sign(np.sin((GX+.6*GY)/95.))+0*GY).astype('f4')   # iki malzeme, sinirlari figurun kenarini keser
def boyali():
    a=renk(150+8*bulut(8,30)+.5*ince,(1.,1.,.97)); b=((GX%620)>330)&((GY%410)>120); a[b]=(a*np.float32((1.05,.62,.3)))[b]; d=((GX%450)<60); a[d]=(a*np.float32((.5,.8,1.15)))[d]; return a
B={'p-serit':lambda:np.where((seritler>100)[...,None],renk(168+6*bulut(8,30)+.5*ince,(1.,.99,.95)),renk(128+6*bulut(8,30)+.5*ince,(1.15,1.05,.45))).astype('f4'),'p-kar':lambda:renk(206+10*bulut(6,24)+.5*ince,(.97,1.,1.05)),'p-gece':lambda:renk(30+7*bulut(9,40)+.6*ince+.3*panel,(.85,1.,1.25)),'p-boya':boyali}
T={'p-serit':('scooter',.4),'p-kar':('motor',.5),'p-gece':('helmet',1.3),'p-boya':('motosiklet',.5)}
YOL={'p-serit':[(0,0),(-9,0),(-19,1),(-31,0),(43,1),(38,0),(26,-1),(13,0),(-10,0),(-23,0)],'p-kar':[(0,0),(-7,0),(-15,0),(-22,1),(-27,0),(-23,0),(-14,-1),(-8,0),(-16,0),(-21,0)],'p-gece':[(0,0),(17,0),(25,-1),(8,0),(-48,0),(-37,-1),(-21,-1),(9,0),(27,0),(40,0)],'p-boya':[(0,0)]*10}
YUR=[0,10,17,24,28,26,20,15,19,25]
o=open(out,'wb'); K=open(out+'.kat','wb'); kucult=lambda z:cv2.resize(z,(W,H),interpolation=cv2.INTER_AREA); orta=lambda z:z[1::3,1::3]
for a in ad:
    cx=760. if YOL[a][2][0]<0 else 310.; cy=50.; yx=150.; BA=B[a](); FA=(buyuk(T[a][0],2600)*T[a][1]).astype('f4')
    for t in range(L):
        vx,vy=YOL[a][t]; cx+=vx; cy+=vy; f=pen(BA,cx,cy); mv=np.zeros((H3,W3,2),'f4'); mv[...,0],mv[...,1]=(vx,vy) if t else (0,0); kat=np.zeros((H3,W3),'u1'); s,s0=1.6*np.sin(.8*t),1.6*np.sin(.8*(t-1))
        if a=='p-boya': yx+=YUR[t]; m=kisi(yx,205,130,1.*t)>0; g=pen(FA,320-yx,110); f[m]=g[m]; mv[m]=(-YUR[t],0) if t else 0; kat[m]=1
        if a=='p-gece': m=poli([(330,400),(360,250+2*s),(392,236+2*s),(430,244+2*s),(470,400)],[(372,262+2*s),(384,196+2*s),(396,196+2*s),(404,262+2*s)])>0; g=pen(FA,150,120-2*s); f[m]=g[m]; mv[m]=(0,-2*(s-s0)) if t else 0; kat[m]=1
        elif a!='p-boya': bx=300; m=omuz(bx,262+s,150)>0; g=pen(FA,240,170-s); f[m]=g[m]; mv[m]=(0,-(s-s0)) if t else 0; kat[m]=1
        c=kucult(f); c=np.rint((c+rg.normal(0,.6,(H,W,1))).clip(0,255)).astype('u1'); p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); o.write(p); o.write(p); o.write(orta(mv).astype('<f2').tobytes()); o.write(np.full((H,W),.5,'<f4').tobytes()); K.write(orta(kat).tobytes())
o.close(); K.close(); json.dump(dict(ad=ad,W=W,H=H,L=L,yol={a:YOL[a] for a in ad},iz=list(range(len(ad))),isik={}),open(out+'.json','w')); print(ad)
