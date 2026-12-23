"""sinav5_veri.py CIKTI : besinci sinav, derinlik vermeyen eski oyunlar icin 10 sahne x 10 kare (640x384). Hareketler, kesitler ve duvarlar ayarda kullanilmadi.
kask-siva, kask-panel (kamera doner) | duvar-iki (gri duz duvar, duran ve yuruyen) | silah-dar | kosu-karanlik | direk (iki ince direk) | egilme (dikey) | arac (genis, hizli) | namlu (parlama) | gece-yuruyus (dusuk kontrast)"""
import sys,json,numpy as np,cv2
src=open('/home/claude/sade/cizgi/sinav3_veri.py').read(); exec(src[src.index('import sys'):src.index("ad=['kask-karsi'")])
ad=['kask-siva','kask-panel','duvar-iki','silah-dar','kosu-karanlik','direk','egilme','arac','namlu','gece-yuruyus']
A={k:im(k) for k in('mermer','waw_koyu','sponza','araba2','tombgolge','neon','isinizleme')}; A.update({k+'_k':im(k,1100) for k in('helmet','araba2','scooter','motosiklet','tombraider','motor')})
rg=np.random.default_rng(5151); leke=cv2.resize(rg.normal(0,1,(9,22)).astype('f4'),(W+900,H+160),interpolation=cv2.INTER_CUBIC); ince_=cv2.GaussianBlur(rg.normal(0,1,(H+160,W+900)).astype('f4'),(0,0),1.)*2.2; YX=np.mgrid[:H+160,:W+900].astype('f4')
panel=np.where((YX[1]%170<3)|(YX[0]%128<3),-26,0)+np.where((YX[1]%170<6)&(YX[1]%170>=3),7,0)+6*np.sin(7.1*np.floor(YX[1]/170)+3.3*np.floor(YX[0]/128))
def zemin(t0,c,x,y,l=1.,g=1.,p=0.): q=t0+l*leke+g*ince_+p*panel; return np.dstack([kay(q.astype('f4'),x,y)*k for k in c])
o=open(out,'wb'); K=open(out+'.kat','wb')
def yaz(f,mv,dep,kat): q=np.dstack([np.rint(f.clip(0,255)).astype('u1'),np.full((H,W),255,'u1')]).tobytes(); o.write(q); o.write(q); o.write(mv.astype('<f2').tobytes()); o.write(dep.astype('<f4').tobytes()); K.write(kat.astype('u1').tobytes())
silah=poli([(360,400),(452,250),(474,244),(520,268),(606,322),(660,340),(660,400)])
for a in ad:
    cx=cy=0.
    for t in range(L):
        mv=np.zeros((H,W,2),'f4'); dep=np.full((H,W),.7,'f4'); kat=np.zeros((H,W),'u1')
        def koy(f,tx,al,V,d=.2):
            f=f*(1-al[...,None])+tx*al[...,None]; k=al>.5; kat[k]=1; dep[k]=d; mv[k]=(-V[0],-V[1]) if t else 0; return f
        def dunya(vx,vy=0.): 
            global cx,cy
            cx+=vx; cy+=vy; mv[...,0]=vx if t else 0; mv[...,1]=vy if t else 0
        if a=='kask-siva': dunya([0,9,17,22,22,15,8,-6,-14,-20][t]); f=koy(zemin(168,(1.04,1.,.9),300+cx,60,5.),kay(A['helmet_k'],300,120)*.75,omuz(330,258,150),(0,0))
        elif a=='kask-panel': dunya([0,-8,-15,-23,-27,-21,-12,-19,-26,-14][t],[0,1,2,2,1,-1,-2,-2,0,1][t]); f=koy(zemin(112,(.97,1.,1.02),420+cx,70+cy,4.,1.,1.),kay(A['araba2_k'],240,200)*.7,omuz(300,264,136),(0,0))
        elif a=='duvar-iki': dunya(10.); f=zemin(206,(1.,.995,.985),300+cx,60,2.,.6); f=koy(f,kay(A['tombraider_k'],260,170)*.65,omuz(470,268,112),(0,0)); f=koy(f,kay(A['scooter_k'],420+21*t,220)*.8,kosucu(560-21*t,214,150,.9*t+.4),(-21,0),.25)
        elif a=='silah-dar': dunya([0,14,14,15,16,14,11,14,16,15][t]); f=koy(kay(A['mermer'],250+cx,260)*.95,kay(A['motor_k'],310,250)*.5,silah,(0,0),.1)
        elif a=='kosu-karanlik': dunya(3.); f=koy(kay(A['waw_koyu'],420+cx,300)*1.25,kay(A['motosiklet_k'],380-22*t,200)*.55,kosucu(110+22*t,216,156,1.1*t),(22,0),.25)
        elif a=='direk':
            dunya(9.); f=kay(A['sponza'],520+cx,330)
            for c0 in(150,470): f=koy(f,np.dstack([86+34*np.cos((xx-(c0-30*t))/9)]*3)*np.array([.9,.95,1.],'f4'),np.clip(11-np.abs(xx-(c0-30*t)),0,1),(-30,0),.25)
        elif a=='egilme': dunya(0.,[0,-9,-15,-19,-15,-8,6,13,18,12][t]); f=koy(kay(A['isinizleme'],500,360+cy)*1.05,kay(A['motor_k'],300,240)*.55,silah,(0,0),.1)
        elif a=='arac': f=kay(A['tombgolge'],430,300)*1.1; x=560-41*t; f=koy(f,kay(A['araba2_k'],520+41*t,240)*.9,poli([(x,150),(x+90,118),(x+250,118),(x+300,170),(x+380,186),(x+380,290),(x,290)]),(-41,0))
        elif a=='namlu': dunya(6.); f=koy(kay(A['araba2'],480+cx,380)*.6,kay(A['motor_k'],310,250)*.4,silah,(0,0),.1); f=f*(1+(1.3 if t in(5,8) else 0)*np.exp(-(((xx-455)/210)**2+((yy-235)/170)**2)))[...,None]
        else: dunya(-4.); f=.5*kay(A['neon'],600+cx,300)+26; f=koy(f,.3*kay(A['tombraider_k'],300-9*t,200)+30,kosucu(420-15*t,220,158,.7*t+1.),(-15,0),.3)
        yaz(f,mv,dep,kat)
json.dump(dict(ad=ad,L=L,iz=list(range(10)),isik={'8':[5,6,7,8,9]},duragan=[]),open(out+'.json','w')); o.close(); K.close(); print(ad)
