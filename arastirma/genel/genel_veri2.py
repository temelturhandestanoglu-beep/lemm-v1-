"""genel_veri2.py CIKTI [ad,..] : genel sinav (24 Aralik, 16:10), eski oyun yolu (8 bit SDR, derinlik yok, titretme yok, az gren), 4x10. Hicbiri daha once kullanilmadi.
s-cimen (sik, ince dikey doku) | s-ufuk (parlak gok, koyu yer; figur sinirin onunde, kamera iki yone) | s-patlama (iki karelik yerel parlama ve kamera sarsintisi) | s-oyun (World at War karesi duvar olarak, yalniz yerelde)"""
import sys
src=open('/home/claude/renk/cronos_veri.py').read(); ns=src[src.index('import sys'):src.index("B={'c-duz'")]
ns=ns.replace("TUM=['c-duz','c-doku','c-acik','c-koridor','c-fener']","TUM=['s-cimen','s-ufuk','s-patlama','s-oyun']").replace('default_rng(2077)','default_rng(24121611)').replace('GW,GH=W3+2400,H3+400','GW,GH=W3+3200,H3+900').replace('W,H,L,S=640,384,12,3','W,H,L,S=640,384,10,3'); exec(ns)
def bulut(sy,sx): return cv2.resize(rg.normal(0,1,(sy,sx)).astype('f4'),(GW,GH),interpolation=cv2.INTER_CUBIC)
renk=lambda q,c:np.dstack([q*k for k in c]).astype('f4'); GX,GY=np.meshgrid(np.arange(GW,dtype='f4'),np.arange(GH,dtype='f4'))
def cimen(): z=cv2.GaussianBlur(rg.normal(0,1,(GH,GW)).astype('f4'),(0,0),sigmaX=2.4,sigmaY=15.); return z*(17/z.std())
def ufuk(): yer=(GY>.47*GH+26*np.sin(GX/310)+9*np.sin(GX/83)).astype('f4'); return renk(204+7*bulut(5,20)+.3*ince,(.94,1.,1.08))*(1-yer)[...,None]+renk(56+9*bulut(12,60)+1.3*ince,(1.12,1.,.8))*yer[...,None]
B={'s-cimen':lambda:renk(84+cimen()+7*bulut(8,38),(.82,1.12,.56)),'s-ufuk':ufuk,'s-patlama':lambda:renk(101+11*bulut(9,42)+.9*ince+.6*panel,(1.02,1.,.93)),'s-oyun':lambda:buyuk('waw2',4300).astype('f4')}
T={'s-cimen':('araba2',.42),'s-ufuk':('motosiklet',.4),'s-patlama':('helmet',.42),'s-oyun':('scooter',.4)}
YOL={'s-cimen':[(0,0),(9,0),(20,0),(34,1),(41,0),(36,-1),(22,0),(11,0),(-13,0),(-30,0)],'s-ufuk':[(0,0),(-11,3),(-24,7),(-33,10),(-29,8),(-16,-4),(8,-12),(26,-9),(37,-3),(28,2)],
 's-patlama':[(0,0),(4,-2),(-7,5),(9,-6),(-8,7),(10,-5),(-9,4),(6,-7),(-5,6),(3,-3)],'s-oyun':[(0,0),(-12,0),(-26,0),(-37,1),(-33,0),(-19,-1),(-7,0),(14,0),(29,0),(38,0)]}
ISIK={5:1.35,6:.8}
o=open(out,'wb'); K=open(out+'.kat','wb'); kucult=lambda z:cv2.resize(z,(W,H),interpolation=cv2.INTER_AREA); orta=lambda z:z[1::3,1::3]
for a in ad:
    cx=820. if YOL[a][2][0]<0 else 330.; cy=70.; BA=B[a](); FA=(buyuk(T[a][0],2600)*T[a][1]).astype('f4')
    if a=='s-oyun': cx,cy=640.,300.
    for t in range(L):
        vx,vy=YOL[a][t]; cx+=vx; cy+=vy; f=pen(BA,cx,cy); mv=np.zeros((H3,W3,2),'f4'); mv[...,0],mv[...,1]=(vx,vy) if t else (0,0); kat=np.zeros((H3,W3),'u1'); s,s0=1.5*np.sin(.85*t+.3),1.5*np.sin(.85*(t-1)+.3)
        m=omuz(310,262+s,150)>0; g=pen(FA,250,160-s); f[m]=g[m]; mv[m]=(0,-(s-s0)) if t else 0; kat[m]=1
        if a=='s-patlama' and t in ISIK: r=((xx/S-470)/170)**2+((yy/S-150)/140)**2; f=f*(1+ISIK[t]*np.exp(-r))[...,None]
        c=kucult(f); c=np.rint((c+rg.normal(0,.6,(H,W,1))).clip(0,255)).astype('u1'); p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); o.write(p); o.write(p); o.write(orta(mv).astype('<f2').tobytes()); o.write(np.full((H,W),.5,'<f4').tobytes()); K.write(orta(kat).tobytes())
o.close(); K.close(); json.dump(dict(ad=ad,W=W,H=H,L=L,yol={a:YOL[a] for a in ad},iz=list(range(len(ad))),isik={str(ad.index('s-patlama')):[5,6,7]} if 's-patlama' in ad else {}),open(out+'.json','w')); print(ad)
