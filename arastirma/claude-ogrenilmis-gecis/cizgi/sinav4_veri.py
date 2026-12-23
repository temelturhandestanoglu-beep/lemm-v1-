"""sinav4_veri.py CIKTI : dorduncu sinav, 10 sahne x 10 kare (640x384). Uc zorunlu olcu (ortalama kenar izi, acik duvar, kask arkasi ton) icin yeni sahneler; hareketler, kesitler ve cizilmis arka planlar ayarda kullanilmadi.
kask-koyu, kask-tugla, kask-yavas (kaskli karakter, kamera doner) | acik-duvar2 (beyaz duvar, iki karakter) | kamyon (genis nesne, duz yol) | capraz (iki kosucu) | sutun (yakin sutunlar) | sis (dusuk kontrast) | patlama (titrek isik) | asagi (kamera asagi, silah)"""
import sys,json,numpy as np,cv2
src=open('/home/claude/sade/cizgi/sinav3_veri.py').read(); exec(src[src.index('import sys'):src.index("ad=['kask-karsi'")])
ad=['kask-koyu','kask-tugla','kask-yavas','acik-duvar2','kamyon','capraz','sutun','sis','patlama','asagi']
A={k:im(k) for k in('orman','kemer','bilimkurgu','witcher3','alien','gemi')}; A.update({k+'_k':im(k,1100) for k in('helmet','motosiklet','araba','scooter','tombraider','fsr4')})
ev=sokak.street(W,H,520,909).astype('f4'); rg=np.random.default_rng(4242); gren=cv2.GaussianBlur(rg.normal(0,1,(H+80,W+900)).astype('f4'),(0,0),1.3)*2.0; bulut=cv2.resize(rg.normal(0,1,(14,30)).astype('f4'),(W+900,H+80),interpolation=cv2.INTER_CUBIC)*4
o=open(out,'wb'); K=open(out+'.kat','wb')
def yaz(f,mv,dep,kat): q=np.dstack([np.rint(f.clip(0,255)).astype('u1'),np.full((H,W),255,'u1')]).tobytes(); o.write(q); o.write(q); o.write(mv.astype('<f2').tobytes()); o.write(dep.astype('<f4').tobytes()); K.write(kat.astype('u1').tobytes())
duvar=lambda t0,c,x,g=1.,b=0.:np.dstack([(t0+b*bulut[30:30+H,int(300+x):int(300+x)+W]+g*gren[30:30+H,int(300+x):int(300+x)+W]+8*np.sin((xx+x)/230))*k for k in c])
for a in ad:
    cam=0.
    for t in range(L):
        mv=np.zeros((H,W,2),'f4'); dep=np.full((H,W),.7,'f4'); kat=np.zeros((H,W),'u1')
        def koy(f,tx,al,V,d=.2):
            f=f*(1-al[...,None])+tx*al[...,None]; k=al>.5; kat[k]=1; dep[k]=d; mv[k]=(-V[0],-V[1]) if t else 0; return f
        if a=='kask-koyu': V=[0,-12,-18,-24,-24,-20,-28,-16,-22,-10][t]; cam+=V; f=duvar(52,(.86,.95,1.16),cam,.8,.9); mv[...,0]=V if t else 0; f=koy(f,kay(A['helmet_k'],340,150)*1.2,omuz(300,262,140),(0,0))
        elif a=='kask-tugla': V=[0,6,12,19,25,25,18,11,-7,-15][t]; Vy=[0,2,2,-2,-3,1,2,0,-2,1][t]; cam+=V; cy=sum([0,2,2,-2,-3,1,2,0,-2,1][:t+1]); f=cv2.warpAffine(ev,np.float32([[1,0,90+cam],[0,1,30+cy]]),(W,H),flags=cv2.INTER_CUBIC|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT)*1.05; mv[...,0]=V if t else 0; mv[...,1]=Vy if t else 0; f=koy(f,kay(A['araba_k'],250,190)*.8,omuz(350,256,146),(0,0))
        elif a=='kask-yavas': V=4.; f=duvar(96,(1.1,1.,.82),V*t,1.,1.1); mv[...,0]=V if t else 0; f=koy(f,kay(A['motosiklet_k'],120,230)*.65,omuz(290,250,155),(0,0))
        elif a=='acik-duvar2': V=-16.; f=duvar(228,(1.,.99,.96),V*t,.5,.5); mv[...,0]=V if t else 0; f=koy(f,kay(A['tombraider_k'],200,150)*.6,omuz(190,270,105),(0,0)); f=koy(f,kay(A['fsr4_k'],500,100)*.7,omuz(450,276,96),(0,0),.25)
        elif a=='kamyon': f=duvar(88,(1.,1.,1.02),0,1.5,1.4); x=-260+48*t; f=koy(f,np.roll(kay(A['araba_k'],120,170)*1.1,48*t,1),poli([(x,120),(x+210,120),(x+210,96),(x+300,104),(x+330,190),(x+330,300),(x,300)]),(48,0))
        elif a=='capraz':
            f=kay(A['witcher3'],300,420)*1.1
            for c0,v,b,tx,ph in((70,25,150,'scooter_k',.3),(590,-21,170,'helmet_k',1.4)): f=koy(f,kay(A[tx],350-v*t,210),kosucu(c0+v*t,214,b,1.2*t+ph),(v,0),.25)
        elif a=='sutun':
            V=11.; f=kay(A['kemer'],250+V*t,300)*1.15; mv[...,0]=V if t else 0; W2=25.
            for c0 in(40,330,620): f=koy(f,np.dstack([110+40*np.cos((xx-(c0-W2*t))/18)]*3)*np.array([1.,.93,.8],'f4'),np.clip(24-np.abs(xx-(c0-W2*t)),0,1),(-W2,0),.25)
        elif a=='sis': f=duvar(142,(.97,1.,1.03),2*t,.5,.8); mv[...,0]=2 if t else 0; al=kosucu(180+13*t,220,160,.8*t); f=koy(f,.35*kay(A['gemi'],500-13*t,300)+.65*128,al,(13,0),.3)
        elif a=='patlama': V=8.; g=[1.,1.,1.35,.95,1.6,1.1,1.45,1.,1.25,1.05][t]; f=kay(A['alien'],300+V*t,380)*.7; mv[...,0]=V if t else 0; f=koy(f,kay(A['araba_k'],300,240)*.7,omuz(340,270,120),(0,0)); f=f*g+10*(g-1)
        else: V=21.; f=kay(A['bilimkurgu'],700,150+V*t)*1.1; mv[...,1]=V if t else 0; f=koy(f,kay(A['motosiklet_k'],300,260)*.6,poli([(300,400),(410,262),(446,238),(486,250),(540,330),(640,362),(640,400)]),(0,0),.1)
        yaz(f,mv,dep,kat)
json.dump(dict(ad=ad,L=L,iz=list(range(10)),isik={'8':[2,3,4,5,6,7,8,9]},duragan=[]),open(out+'.json','w')); o.close(); K.close(); print(ad)
