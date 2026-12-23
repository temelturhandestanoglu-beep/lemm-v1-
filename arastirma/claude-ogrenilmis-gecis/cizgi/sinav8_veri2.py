"""sinav8_veri2.py CIKTI [ad,..] : sekizinci sinavin eski oyun yolu (8 bit SDR, derinlik yok, titretme yok, az gren). 640x384, 10 kare. Hicbiri ayarda kullanilmadi.
o-cakim : gri siva, 3. ve 5. karede simsek, 8. karede daha zayif; kamera doner, omuz ustu karakter
o-ates  : tugla duvar, elde silah; 2, 4, 5, 8. karelerde namlu parlamasi (yerel, sari)
o-lamba : iki renk boya; 3. karede isik soner, 7. karede geri gelir
o-kosu  : yuruyen kisi, sabit kamera; 4. karede tepeden lamba yanar (yerel), kalir
o-duz   : olagan, isik sabit, lekeli duvar, hizli donus"""
import sys
src=open('/home/claude/renk/cronos_veri.py').read(); ns=src[src.index('import sys'):src.index("B={'c-duz'")]
ns=ns.replace("TUM=['c-duz','c-doku','c-acik','c-koridor','c-fener']","TUM=['o-cakim','o-ates','o-lamba','o-kosu','o-duz']").replace('default_rng(2077)','default_rng(660417)').replace('GW,GH=W3+2400,H3+400','GW,GH=W3+3000,H3+400').replace('W,H,L,S=640,384,12,3','W,H,L,S=640,384,10,3'); exec(ns)
def bulut(sy,sx): return cv2.resize(rg.normal(0,1,(sy,sx)).astype('f4'),(GW,GH),interpolation=cv2.INTER_CUBIC)
renk=lambda q,c:np.dstack([q*k for k in c]).astype('f4'); GX,GY=np.meshgrid(np.arange(GW,dtype='f4'),np.arange(GH,dtype='f4')); ust=(GY<.55*GH).astype('f4')
def tugla():
    bh,bw=66,192; r=(np.arange(GH)//bh); q=np.zeros((GH,GW),'f4')
    for i in np.unique(r): k=(np.arange(GW)+(i%2)*bw//2)//bw; t=rg.uniform(-12,12,k.max()+1).astype('f4'); q[r==i]=t[k]-26*(((np.arange(GW)+(i%2)*bw//2)%bw)<8)
    q[(np.arange(GH)%bh)<8]=-26; return q
B={'o-cakim':lambda:renk(102+12*bulut(9,42)+.7*ince,(.97,1.,1.02)),'o-ates':lambda:renk(74+tugla()+1.*ince,(1.2,.93,.78)),'o-lamba':lambda:renk(156+6*bulut(7,32)+.5*ince,(.96,1.02,.92))*ust[...,None]+renk(74+5*bulut(8,34)+.6*ince,(1.1,.97,.85))*(1-ust[...,None]),
 'o-kosu':lambda:renk(82+9*bulut(8,38)+.7*ince+.6*panel,(1.,1.,.96)),'o-duz':lambda:renk(118+11*bulut(9,40)+.6*ince,(1.02,1.,.94))}
T={'o-cakim':('scooter',.4),'o-ates':('motor',.35),'o-lamba':('helmet',.45),'o-kosu':('araba',.4),'o-duz':('motosiklet',.5)}
YOL={'o-cakim':[(0,0),(9,0),(19,0),(28,1),(33,0),(29,0),(20,-1),(12,0),(19,0),(27,0)],'o-ates':[(0,0),(5,0),(12,0),(18,1),(22,0),(19,0),(13,-1),(-3,0),(-11,0),(-17,0)],'o-lamba':[(0,0),(-8,0),(-17,0),(-25,1),(-29,0),(-24,0),(-16,-1),(-10,0),(-17,0),(-25,0)],'o-kosu':[(0,0)]*10,'o-duz':[(0,0),(13,0),(28,0),(41,1),(48,1),(39,0),(24,-1),(11,0),(-9,0),(-24,0)]}
YUR=[0,8,12,16,20,22,18,14,11,16]; CAK={3:(1.6,1.68,1.8),5:(1.75,1.8,1.95),8:(1.25,1.28,1.35)}; ATES=(2,4,5,8)
o=open(out,'wb'); K=open(out+'.kat','wb'); kucult=lambda z:cv2.resize(z,(W,H),interpolation=cv2.INTER_AREA); orta=lambda z:z[1::3,1::3]
for a in ad:
    cx=700. if YOL[a][2][0]<0 else 240.; cy=50.; yx=150.; BA=B[a](); FA=(buyuk(T[a][0],2600)*T[a][1]).astype('f4')
    for t in range(L):
        vx,vy=YOL[a][t]; cx+=vx; cy+=vy; f=pen(BA,cx,cy); mv=np.zeros((H3,W3,2),'f4'); mv[...,0],mv[...,1]=(vx,vy) if t else (0,0); kat=np.zeros((H3,W3),'u1'); s,s0=1.6*np.sin(.8*t),1.6*np.sin(.8*(t-1))
        if a=='o-kosu': yx+=YUR[t]; m=kisi(yx,205,130,1.*t)>0; g=pen(FA,320-yx,110); f[m]=g[m]; mv[m]=(-YUR[t],0) if t else 0; kat[m]=1
        elif a=='o-ates': m=poli([(330,400),(360,250+2*s),(392,236+2*s),(430,244+2*s),(470,400)],[(372,262+2*s),(384,196+2*s),(396,196+2*s),(404,262+2*s)])>0; g=pen(FA,150,120-2*s); f[m]=g[m]; mv[m]=(0,-2*(s-s0)) if t else 0; kat[m]=1
        else: m=omuz(300,262+s,150)>0; g=pen(FA,240,170-s); f[m]=g[m]; mv[m]=(0,-(s-s0)) if t else 0; kat[m]=1
        if a=='o-cakim' and t in CAK: f=f*np.float32(CAK[t])
        if a=='o-ates' and t in ATES: r=np.exp(-(((xx/S-390)/180)**2+((yy/S-150)/140)**2)); f=f*(1+np.float32((2.3,1.7,.8))*r[...,None])+np.float32((70,46,14))*r[...,None]**4
        if a=='o-lamba' and 3<=t<7: f=f*np.float32((.46,.5,.58))
        if a=='o-kosu' and t>=4: r=((xx/S-330)/190)**2+((yy/S-150)/160)**2; f=f*(1+np.float32((1.5,1.35,1.))/(1+np.exp(7*(r-1)))[...,None])
        c=kucult(f); c=np.rint((c+rg.normal(0,.6,(H,W,1))).clip(0,255)).astype('u1'); p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); o.write(p); o.write(p); o.write(orta(mv).astype('<f2').tobytes()); o.write(np.full((H,W),.5,'<f4').tobytes()); K.write(orta(kat).tobytes())
o.close(); K.close(); json.dump(dict(ad=ad,W=W,H=H,L=L,yol={a:YOL[a] for a in ad}),open(out+'.json','w')); print(ad)
