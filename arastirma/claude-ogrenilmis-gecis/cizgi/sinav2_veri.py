"""sinav2_veri.py CIKTI : ikinci sinav, 10 gorulmemis sahne x 10 kare (640x384). Kaynak resimler ve hareketler bu kuralin ayarinda hic kullanilmadi.
kask-donus | duz-duvar | kapi | iki-nesne (biri vektorsuz) | yavas | yaklasma+silah | kar (parlak, hizli) | arayuz (vektoru yanlis) | titrek-isik | dusus (dikey)"""
import sys,json,numpy as np,cv2; sys.path.insert(0,'/home/claude/iz/egitim'); import veri2 as v
cv2.setNumThreads(2); W,H,L=640,384,10; out=sys.argv[1]; r=np.random.default_rng(230327); no={b[0]:a for a,b in v.KAY.items()}; yy,xx=np.mgrid[:H,:W].astype('f4')
def im(ad,en=1900): a=v.oku(no[ad]); return cv2.resize(a,(en,int(a.shape[0]*en/a.shape[1])),interpolation=cv2.INTER_AREA if a.shape[1]>en else cv2.INTER_CUBIC).astype('f4')
def kay(a,x,y,oz=1.): return cv2.warpAffine(a,np.float32([[oz,0,x],[0,oz,y]]),(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT)
S4=4
def poli(*P):
    m=np.zeros((H*S4,W*S4),'u1')
    for p in P: cv2.fillPoly(m,[np.round(np.float64(p)*S4).astype(int)],255)
    return cv2.resize(m,(W,H),interpolation=cv2.INTER_AREA).astype('f4')/255
def asker(cx,cy,b,adim=0.):        # yandan yuruyen, sirt cantali, migferli
    d=lambda x,y,rx,ry:[(cx+(x+rx*np.cos(q))*b,cy+(y+ry*np.sin(q))*b) for q in np.linspace(0,2*np.pi,28,False)]; p=lambda *q:[(cx+x*b,cy+y*b) for x,y in q]
    return poli(d(.02,-.8,.2,.16),d(.05,-.68,.13,.17),p((-.2,-.55),(.2,-.52),(.22,.1),(-.18,.12)),p((-.42,-.5),(-.18,-.52),(-.17,-.02),(-.4,-.06)),p((.1,-.45),(.2,-.4),(.5+adim,-.1),(.42+adim,-.02)),p((-.16,.08),(.02,.08),(-.05-adim,.98),(-.2-adim,.98)),p((.02,.08),(.2,.08),(.2+adim,.98),(.05+adim,.98)))
def tufek(b): return poli([(300,384+40),(352,268+b),(362,226+b),(380,212+b),(398,214+b),(410,250+b),(520,310+b),(640,342+b),(640,424)],[(376,188+b),(383,188+b),(384,214+b),(375,214+b)])
ad=['kask-donus','duz-duvar','kapi','iki-nesne','yavas','yaklasma-silah','kar','arayuz','titrek-isik','dusus']
A={k:im(k) for k in('bilimkurgu','gi_renk','fsr4','alien','waw_koyu','kar','isinizleme','gi_yansima','motor')}; A.update({k+'_k':im(k,1100) for k in('araba2','helmet','tombgolge','motor','alien')})
o=open(out,'wb'); K=open(out+'.kat','wb')
def yaz(f,mv,dep,kat): q=np.dstack([np.rint(f.clip(0,255)).astype('u1'),np.full((H,W),255,'u1')]).tobytes(); o.write(q); o.write(q); o.write(mv.astype('<f2').tobytes()); o.write(dep.astype('<f4').tobytes()); K.write(kat.astype('u1').tobytes())
yazi=np.zeros((H,W),'u1')
for i,(t,x,y,b) in enumerate((('OBJECTIVE  REACH THE GATE',24,34,.55),('120',560,360,.9),('HP 74',24,360,.7),('PRESS E TO OPEN',236,250,.6))): cv2.putText(yazi,t,(x,y),cv2.FONT_HERSHEY_DUPLEX,b,255,1 if b<.7 else 2,cv2.LINE_AA)
yazi=yazi.astype('f4')/255; golge=cv2.dilate(yazi,np.ones((3,3)))
for i,a in enumerate(ad):
    cam=0.
    for t in range(L):
        mv=np.zeros((H,W,2),'f4'); dep=np.full((H,W),.72,'f4'); kat=np.zeros((H,W),'u1')
        def koy(f,tx,al,V,d=.22,vek=True):       # V: ekrandaki hareketi (piksel/kare)
            f=f*(1-al[...,None])+tx*al[...,None]; k=al>.5; kat[k]=1; dep[k]=d
            if vek: mv[k]=(-V[0],-V[1]) if t else 0
            return f
        if a=='kask-donus':                       # karakter ekranda sabit, kamera donuyor ve yon degistiriyor; ikisi de koyu
            V=13. if t<5 else -16.; cam+=V if t else 0; f=kay(A['bilimkurgu'],640+cam,330)*.62; mv[...,0]=V if t else 0; f=koy(f,kay(A['araba2_k'],560,150)*.55,asker(300,228,176,.03*np.sin(t)),(0,0))
        elif a=='duz-duvar':                      # neredeyse duz duvar: iz icin en zor yuzey
            g=96+22*np.sin(xx/210+.4)+12*np.cos(yy/150); f=np.dstack([g*1.04,g,g*.9])+1.2*cv2.GaussianBlur(np.random.default_rng(5).normal(0,1,(H,W)).astype('f4'),(0,0),.8)[...,None]*2; f=koy(f,kay(A['helmet_k'],420-18*t,250)*.8,asker(150+18*t,226,170,.1*np.sin(1.2*t)),(18,0))
        elif a=='kapi':                           # surgulu iki kanat acilir, arkasindaki oda gorunur
            f=kay(A['gi_renk'],560,300)*.9; y=17*t; tx=kay(A['motor'],300,420)*.45
            f=koy(f,np.roll(tx,-y,1),poli([(60-y,-4),(318-y,-4),(318-y,388),(60-y,388)]),(-17,0)); f=koy(f,np.roll(tx,y,1),poli([(322+y,-4),(580+y,-4),(580+y,388),(322+y,388)]),(17,0))
        elif a=='iki-nesne':                      # zit yonde iki kisi; arkadakinin vektoru yok (eski motorlar)
            f=kay(A['fsr4'],900,420); f=koy(f,kay(A['tombgolge_k'],300+11*t,200)*2.2,asker(520-11*t,226,118,.08*np.cos(t)),(-11,0),.4,False); f=koy(f,kay(A['araba2_k'],260-15*t,160),asker(120+15*t,232,160,.09*np.sin(t)),(15,0))
        elif a=='yavas':                          # yarim piksellik yavas kamera, ince ayrintili sahne
            V=(.7,.35); f=kay(A['alien'],420+V[0]*t,250+V[1]*t); mv[:]=V if t else 0; f=koy(f,kay(A['motor_k'],300,260)*.7,asker(410,240,130),(0,0))
        elif a=='yaklasma-silah':
            z=.955**t; f=kay(A['waw_koyu'],760-W*z/2,420-H*z/2,z*1.0); mv[...,0]=(xx+.5-W/2)*(.955-1) if t else 0; mv[...,1]=(yy+.5-H/2)*(.955-1) if t else 0; b=2.5*np.sin(1.1*t); f=koy(f,kay(A['araba2_k'],330,330-b)*.6,tufek(b),(0,2.5*(np.sin(1.1*t)-np.sin(1.1*(t-1)))),.1)
        elif a=='kar':
            V=-44.; f=kay(A['kar'],900+V*(t-5),420); mv[...,0]=V if t else 0; f=koy(f,kay(A['tombgolge_k'],260,150)*1.3,asker(330,236,168,.06*np.sin(1.4*t)),(0,0))
        elif a=='arayuz':                         # oyun arayuze vektor vermez: yazinin altindaki dunyanin vektoru
            V=9.; f=kay(A['isinizleme'],520+V*t,240); mv[...,0]=V if t else 0; f=f*(1-golge[...,None]*.85)+np.array([236,232,214],'f4')*yazi[...,None]
        elif a=='titrek-isik':
            V=6.; f=kay(A['gi_yansima'],620+V*t,320)*.7; mv[...,0]=V if t else 0; f=koy(f,kay(A['alien_k'],200,180)*.8,asker(250,232,150),(0,0)); f=f*(1+[0,0,.35,.35,0,.5,0,0,.3,0][t]*np.exp(-((xx-430)**2+(yy-120)**2)/(2*170.**2)))[...,None]
        else:                                     # dusus: goruntu dikey kayar, kisi ekranda
            V=23.; f=kay(A['motor'],900,170+V*t); mv[...,1]=V if t else 0; f=koy(f,kay(A['helmet_k'],480,300)*.9,asker(330,220,150,.12),(0,0))
        yaz(f,mv,dep,kat)
json.dump(dict(ad=ad,L=L,iz=[0,1,2,3,4,5,6,8,9],isik={'8':[2,3,4,5,6,8,9]},duragan=[]),open(out+'.json','w')); o.close(); K.close(); print(ad)
