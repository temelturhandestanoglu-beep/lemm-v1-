"""sinav6_veri.py CIKTI [ad,ad..] : altinci sinav, 10 sahne x 10 kare (640x384). Hareketler, kesitler, duvarlar ve arka plan resimlerinin cogu ayarda ve onceki sinavlarda kullanilmadi.
kask-gri (duz gri duvar, hizli donus), kask-lamba (dokulu ic mekan, capraz donus) | acik-duvar3 (acik mavi duvar, kosan kisi + duran) | uc-direk (uc ince direk, kamera ters yone) | kapi-ac (yana kayan kapi, karanlik ic) | silah-hizli (hizli donus, silah) | zipla (dikey, omuz ustu) | kovalama (iki kisi ayni yone, farkli hizda) | cakma (iki kare isik, omuz ustu) | uzak (uc kucuk kisi, sakin duvar)"""
import sys,json,numpy as np,cv2
src=open('/home/claude/sade/cizgi/sinav3_veri.py').read(); exec(src[src.index('import sys'):src.index("ad=['kask-karsi'")])
TUM=['kask-gri','kask-lamba','acik-duvar3','uc-direk','kapi-ac','silah-hizli','zipla','kovalama','cakma','uzak']; ad=sys.argv[2].split(',') if len(sys.argv)>2 else TUM
A={k:im(k) for k in('satranc','lamba','gi_renk','gi_yansima','waw_renk','sponza')}; A.update({k+'_k':im(k,1100) for k in('helmet','motosiklet','araba','tombraider','motor','kar','scooter')})
rg=np.random.default_rng(6606); leke=cv2.resize(rg.normal(0,1,(7,17)).astype('f4'),(W+1000,H+300),interpolation=cv2.INTER_CUBIC); ince_=cv2.GaussianBlur(rg.normal(0,1,(H+300,W+1000)).astype('f4'),(0,0),.9)*1.9
def zemin(t0,c,x,y,l=1.,g=1.): q=(t0+l*leke+g*ince_).astype('f4'); return np.dstack([kay(q,x,y)*k for k in c])
o=open(out,'wb'); K=open(out+'.kat','wb')
def yaz(f,mv,dep,kat): q=np.dstack([np.rint(f.clip(0,255)).astype('u1'),np.full((H,W),255,'u1')]).tobytes(); o.write(q); o.write(q); o.write(mv.astype('<f2').tobytes()); o.write(dep.astype('<f4').tobytes()); K.write(kat.astype('u1').tobytes())
silah=poli([(330,400),(430,262),(452,252),(500,280),(590,330),(660,352),(660,400)])
for a in ad:
    cx=cy=0.
    for t in range(L):
        mv=np.zeros((H,W,2),'f4'); dep=np.full((H,W),.7,'f4'); kat=np.zeros((H,W),'u1')
        def koy(f,tx,al,V,d=.2):
            f=f*(1-al[...,None])+tx*al[...,None]; k=al>.5; kat[k]=1; dep[k]=d; mv[k]=(-V[0],-V[1]) if t else 0; return f
        def dunya(vx,vy=0.):
            global cx,cy
            cx+=vx; cy+=vy; mv[...,0]=vx if t else 0; mv[...,1]=vy if t else 0
        if a=='kask-gri': dunya([0,11,19,26,30,27,19,10,17,25][t]); f=zemin(134,(1.,1.01,1.03),330+cx,120,7.,.8); f=koy(f,kay(A['motosiklet_k'],260,160)*.6,omuz(286,260,144),(0,0))
        elif a=='kask-lamba': dunya([0,-7,-14,-20,-20,-13,-18,-24,-17,-9][t],[0,-2,-3,-3,-1,2,3,2,1,-1][t]); f=koy(kay(A['lamba'],700+cx,260+cy)*1.05,kay(A['helmet_k'],310,140)*.9,omuz(352,262,138),(0,0))
        elif a=='acik-duvar3': dunya(-9.); f=zemin(214,(.965,.99,1.),420+cx,110,1.6,.55); f=koy(f,kay(A['motor_k'],240,180)*.5,omuz(150,274,104),(0,0)); f=koy(f,kay(A['araba_k'],300-26*t,210)*.7,kosucu(250+26*t,216,152,1.05*t+.2),(26,0),.25)
        elif a=='uc-direk':
            dunya(-8.); f=kay(A['satranc'],760+cx,420)
            for c0,b,g in((60,15,96),(250,9,132),(410,13,70)): f=koy(f,np.dstack([g+.35*g*np.cos((xx-(c0+22*t))/(b*.85))]*3)*np.array([1.,.96,.88],'f4'),np.clip(b-np.abs(xx-(c0+22*t)),0,1),(22,0),.25)
        elif a=='kapi-ac': dunya(0.); x=200-23*t; f=kay(A['gi_renk'],560,330)*.55; f=koy(f,np.roll(kay(A['kar_k'],200,220)*.8,-23*t,1),poli([(x,40),(x+250,40),(x+250,360),(x,360)]),(-23,0),.4)
        elif a=='silah-hizli': dunya([0,-18,-24,-29,-33,-26,-19,-12,-22,-30][t]); f=koy(kay(A['waw_renk'],900+cx,300),kay(A['motor_k'],330,240)*.5,silah,(0,0),.1)
        elif a=='zipla': dunya(0.,[0,-22,-17,-11,-5,2,9,15,21,8][t]); f=koy(kay(A['sponza'],820,430+cy)*1.05,kay(A['tombraider_k'],240,170)*.75,omuz(318,250,150),(0,0))
        elif a=='kovalama':
            dunya(5.); f=kay(A['gi_yansima'],480+cx,360)*1.1
            for c0,w,b,tx,ph in((330,17,146,'scooter_k',.2),(60,31,166,'araba_k',1.7)): f=koy(f,kay(A[tx],330-w*t,210)*.85,kosucu(c0+w*t,216,b,1.15*t+ph),(w,0),.25 if w<20 else .2)
        elif a=='cakma': dunya(13.); f=koy(zemin(92,(1.08,1.,.86),260+cx,90,6.,1.2),kay(A['araba_k'],280,210)*.6,omuz(330,264,132),(0,0)); g=[0,0,0,0,.9,.25,0,.8,0,0][t]; f=f*(1+g*np.exp(-(((xx-470)/240)**2+((yy-130)/190)**2)))[...,None]
        else:
            dunya(2.); f=zemin(118,(.96,1.02,.95),200+cx,60,9.,1.4)
            for c0,w,b,tx,ph in((90,12,58,'tombraider_k',.3),(420,-10,66,'motosiklet_k',1.1),(560,-15,52,'scooter_k',2.)): f=koy(f,kay(A[tx],300-w*t,220)*.7,kosucu(c0+w*t,236,b,1.3*t+ph),(w,0),.3)
        yaz(f,mv,dep,kat)
json.dump(dict(ad=ad,L=L,iz=list(range(len(ad))),isik={str(ad.index('cakma')):[4,5,6,7,8]} if 'cakma' in ad else {},duragan=[]),open(out+'.json','w')); o.close(); K.close(); print(ad)
