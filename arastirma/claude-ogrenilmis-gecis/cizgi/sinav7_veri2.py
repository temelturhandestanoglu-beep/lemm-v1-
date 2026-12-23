"""sinav7_veri2.py CIKTI : yedinci sinavin eski oyun yolu (SDR, derinlik yok), 6x10. Kenar yumusatmali, titretmesiz, az gren.
h-boya | h-leke | h-tugla (cizilmis) | h-yuruyen (kamera sabit) | h-silah (elde silah, donen kamera) | h-iki (iki kisi, biri kosuyor)"""
import sys
src=open('/home/claude/renk/cronos_veri.py').read(); ns=src[src.index('import sys'):src.index("B={'c-duz'")]
ns=ns.replace("TUM=['c-duz','c-doku','c-acik','c-koridor','c-fener']","TUM=['h-boya','h-leke','h-tugla','h-yuruyen','h-silah','h-iki']").replace('default_rng(2077)','default_rng(515151)').replace('GW,GH=W3+2400,H3+400','GW,GH=W3+3000,H3+400').replace('W,H,L,S=640,384,12,3','W,H,L,S=640,384,10,3'); exec(ns)
def bulut(sy,sx): return cv2.resize(rg.normal(0,1,(sy,sx)).astype('f4'),(GW,GH),interpolation=cv2.INTER_CUBIC)
renk=lambda q,c:np.dstack([q*k for k in c]).astype('f4'); GX,GY=np.meshgrid(np.arange(GW,dtype='f4'),np.arange(GH,dtype='f4')); ust=(GY<.5*GH).astype('f4')
def tugla():
    bh,bw=72,216; r=(np.arange(GH)//bh); q=np.zeros((GH,GW),'f4')
    for i in np.unique(r): k=(np.arange(GW)+(i%2)*bw//2)//bw; t=rg.uniform(-14,14,k.max()+1).astype('f4'); q[r==i]=t[k]-30*(((np.arange(GW)+(i%2)*bw//2)%bw)<9)
    q[(np.arange(GH)%bh)<9]=-30; return q
B={'h-boya':lambda:renk(150+5*bulut(7,30),(.95,1.02,.93))*ust[...,None]+renk(62+4*bulut(8,33),(1.12,.96,.82))*(1-ust[...,None]),'h-leke':lambda:renk(84+13*bulut(9,42)+.7*ince,(1.02,1.,.93)),'h-tugla':lambda:renk(96+tugla()+1.1*ince,(1.18,.93,.8)),'h-yuruyen':lambda:renk(128+9*bulut(7,34)+.5*ince,(.98,1.,.98)),'h-silah':lambda:renk(112+8*bulut(8,36)+.8*ince+.6*panel,(1.03,1.,.92)),'h-iki':lambda:renk(74+7*bulut(9,40)+.6*ince+.5*panel,(1.,.99,.96))}
T={'h-boya':('motosiklet',.55),'h-leke':('helmet',.6),'h-tugla':('scooter',.5),'h-yuruyen':('araba2',.5),'h-silah':('motor',.5),'h-iki':('araba',.5)}
YOL={'h-boya':[(0,0),(8,0),(16,0),(25,1),(31,1),(28,0),(19,-1),(10,0),(-7,0),(-18,0)],'h-leke':[(0,0),(-12,0),(-25,0),(-37,1),(-42,1),(-33,0),(-20,-1),(-9,0),(6,0),(19,0)],'h-tugla':[(0,0),(6,0),(13,0),(19,1),(24,0),(21,0),(15,-1),(9,0),(16,0),(22,0)],'h-yuruyen':[(0,0)]*10,'h-silah':[(0,0),(10,0),(21,1),(33,1),(40,0),(36,-1),(25,-1),(13,0),(-9,0),(-24,0)],'h-iki':[(0,0),(4,0),(7,0),(9,0),(8,0),(6,0),(3,0),(0,0),(-4,0),(-7,0)]}
YUR=[0,7,11,15,18,20,17,13,10,14]
o=open(out,'wb'); K=open(out+'.kat','wb'); kucult=lambda z:cv2.resize(z,(W,H),interpolation=cv2.INTER_AREA); orta=lambda z:z[1::3,1::3]
for a in ad:
    cx=700. if YOL[a][2][0]<0 else 240.; cy=50.; yx=150.; BA=B[a](); FA=(buyuk(T[a][0],2600)*T[a][1]).astype('f4')
    for t in range(L):
        vx,vy=YOL[a][t]; cx+=vx; cy+=vy; f=pen(BA,cx,cy); mv=np.zeros((H3,W3,2),'f4'); mv[...,0],mv[...,1]=(vx,vy) if t else (0,0); kat=np.zeros((H3,W3),'u1'); s,s0=1.6*np.sin(.8*t),1.6*np.sin(.8*(t-1))
        if a in('h-yuruyen','h-iki'): yx+=YUR[t]; m=kisi(yx,205,130,1.*t)>0; g=pen(FA,320-yx,110); f[m]=g[m]; mv[m]=(-YUR[t],0) if t else 0; kat[m]=1
        if a=='h-silah': m=poli([(330,400),(360,250+2*s),(392,236+2*s),(430,244+2*s),(470,400)],[(372,262+2*s),(384,196+2*s),(396,196+2*s),(404,262+2*s)])>0; g=pen(FA,150,120-2*s); f[m]=g[m]; mv[m]=(0,-2*(s-s0)) if t else 0; kat[m]=1
        elif a!='h-yuruyen': bx=430 if a=='h-iki' else 300; m=omuz(bx,262+s,150 if a!='h-iki' else 110)>0; g=pen(FA,240,170-s); f[m]=g[m]; mv[m]=(0,-(s-s0)) if t else 0; kat[m]=1
        c=kucult(f); c=np.rint((c+rg.normal(0,.6,(H,W,1))).clip(0,255)).astype('u1'); p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); o.write(p); o.write(p); o.write(orta(mv).astype('<f2').tobytes()); o.write(np.full((H,W),.5,'<f4').tobytes()); K.write(orta(kat).tobytes())
o.close(); K.close(); json.dump(dict(ad=ad,W=W,H=H,L=L,yol={a:YOL[a] for a in ad},iz=list(range(len(ad))),isik={}),open(out+'.json','w')); print(ad)
