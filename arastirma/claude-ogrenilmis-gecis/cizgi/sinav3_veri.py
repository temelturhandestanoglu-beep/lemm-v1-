"""sinav3_veri.py CIKTI : ucuncu sinav, 10 sahne x 10 kare (640x384). Hareketler, kesitler ve cizilmis sokak bu kuralin ayarinda kullanilmadi.
kask-karsi (parlak kask, sisli duvar) | kosan (duz zemin onunde hizli kisi) | sokak-silah (cizilmis tugla sokak) | kapak (dusen levha, dikey acilan yer) | kalabalik (uc kisi) | cit-donus (parmaklik, donen kamera) | acik-duvar (beyaz duvar) | tavan (yukari bakis) | simsek (tek kare isik) | dur-kalk"""
import sys,json,numpy as np,cv2; sys.path[:0]=['/home/claude/iz/egitim','/home/claude/sade/cizgi','/home/claude/sade/stay/tests/motion']; import veri2 as v, stay_scenes as sokak
cv2.setNumThreads(1); W,H,L=640,384,10; out=sys.argv[1]; no={b[0]:a for a,b in v.KAY.items()}; yy,xx=np.mgrid[:H,:W].astype('f4')
def im(ad,en=1900): a=v.oku(no[ad]); return cv2.resize(a,(en,int(a.shape[0]*en/a.shape[1])),interpolation=cv2.INTER_AREA if a.shape[1]>en else cv2.INTER_CUBIC).astype('f4')
def kay(a,x,y,oz=1.): return cv2.warpAffine(a,np.float32([[oz,0,x],[0,oz,y]]),(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT)
S4=4
def poli(*P):
    m=np.zeros((H*S4,W*S4),'u1')
    for p in P: cv2.fillPoly(m,[np.round(np.float64(p)*S4).astype(int)],255)
    return cv2.resize(m,(W,H),interpolation=cv2.INTER_AREA).astype('f4')/255
def yuvar(cx,cy,rx,ry): return [(cx+rx*np.cos(q),cy+ry*np.sin(q)) for q in np.linspace(0,2*np.pi,40,False)]
def omuz(cx,cy,b): p=lambda *q:[(cx+x*b,cy+y*b) for x,y in q]; return poli(yuvar(cx,cy-.62*b,.36*b,.38*b),p((-.5,-.3),(-.28,-.42),(.3,-.42),(.52,-.28),(.7,.9),(-.7,.9)))
def kosucu(cx,cy,b,f): p=lambda *q:[(cx+x*b,cy+y*b) for x,y in q]; s=np.sin(f); return poli(yuvar(cx+.1*b,cy-.8*b,.13*b,.16*b),p((-.12,-.62),(.2,-.6),(.12,.08),(-.18,.06)),p((.02,-.5),(.12,-.56),(.34+.1*s,-.2),(.26+.1*s,-.12)),p((-.1,-.52),(0,-.5),(-.3-.1*s,-.12),(-.38-.1*s,-.2)),p((-.12,0),(.08,0),(.36*s+.02,.52),(.36*s-.14,.5)),p((.36*s-.12,.46),(.36*s+.02,.48),(.5*s-.16,.96),(.5*s-.28,.92)),p((-.08,0),(.12,0),(-.3*s+.14,.5),(-.3*s,.52)),p((-.3*s,.46),(-.3*s+.14,.46),(-.44*s+.1,.98),(-.44*s-.04,.98)))
ad=['kask-karsi','kosan','sokak-silah','kapak','kalabalik','cit-donus','acik-duvar','tavan','simsek','dur-kalk']
A={k:im(k) for k in('kemer','waw_koyu','gemi','orman','witcher3','isinizleme','bilimkurgu','alien')}; A.update({k+'_k':im(k,1000) for k in('scooter','motosiklet','araba','tombraider','helmet','fsr4','kar')})
sk=sokak.street(W,H,420,77).astype('f4'); r=np.random.default_rng(41)
o=open(out,'wb'); K=open(out+'.kat','wb')
def yaz(f,mv,dep,kat): q=np.dstack([np.rint(f.clip(0,255)).astype('u1'),np.full((H,W),255,'u1')]).tobytes(); o.write(q); o.write(q); o.write(mv.astype('<f2').tobytes()); o.write(dep.astype('<f4').tobytes()); K.write(kat.astype('u1').tobytes())
gren=cv2.GaussianBlur(np.random.default_rng(6).normal(0,1,(H+60,W+900)).astype('f4'),(0,0),1.1)*2.2
for a in ad:
    cam=0.
    for t in range(L):
        mv=np.zeros((H,W,2),'f4'); dep=np.full((H,W),.75,'f4'); kat=np.zeros((H,W),'u1')
        def koy(f,tx,al,V,d=.2,vek=True):
            f=f*(1-al[...,None])+tx*al[...,None]; k=al>.5; kat[k]=1; dep[k]=d
            if vek: mv[k]=(-V[0],-V[1]) if t else 0
            return f
        if a=='kask-karsi':                      # genis omuzlu, parlak kaskli karakter; kamera hizlanarak donuyor, duvar sisli ve neredeyse duz
            V=[0,8,14,20,26,30,26,18,10,4][t]; cam+=V; g=118+16*np.sin((xx+cam)/260)+10*np.cos(yy/190)+gren[20:20+H,int(cam):int(cam)+W]; f=np.dstack([g*1.1,g*.86,g*.74]); mv[...,0]=V if t else 0; f=koy(f,kay(A['motosiklet_k'],180,140)*.75,omuz(330,250,150),(0,0))
        elif a=='kosan':
            f=kay(A['gemi'],700,380)*.55+22; f=koy(f,kay(A['araba_k'],420-31*t,220)*1.05,kosucu(90+31*t,214,190,1.5*t),(31,0))
        elif a=='sokak-silah':
            V=[0,5,10,16,22,22,14,4,-8,-18][t]; cam+=V; f=cv2.warpAffine(sk,np.float32([[1,0,60+cam],[0,1,30]]),(W,H),flags=cv2.INTER_CUBIC|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT); mv[...,0]=V if t else 0; s=1.5*np.sin(.8*t); f=koy(f,kay(A['araba_k'],100,250-s)*.45,poli([(330,400+s),(420,262+s),(452,240+s),(500,246+s),(560,300+s),(660,340+s),(660,400+s)]),(0,1.5*(np.sin(.8*t)-np.sin(.8*(t-1)))),.1)
        elif a=='kapak':                         # levha asagi iner, ustunde gizli yer acilir
            f=kay(A['witcher3'],620,240)*.8; y=26*t; f=koy(f,np.roll(kay(A['kar_k'],150,140)*.6,y,0),poli([(150,20+y),(500,20+y),(500,250+y),(150,250+y)]),(0,26))
        elif a=='kalabalik':
            f=kay(A['kemer'],560+3*t,330); mv[...,0]=3 if t else 0
            for c0,vv,b,tx,g in((80,17,120,'scooter_k',.9),(560,-13,150,'helmet_k',1.1),(330,5,175,'tombraider_k',.8)): f=koy(f,kay(A[tx],300-vv*t,160)*g,kosucu(c0+vv*t,232,b,.9*t+c0),(vv,0),.3)
        elif a=='cit-donus':                     # yakin parmaklik dunyadan hizli kayar
            V=7.; f=kay(A['orman'],760+V*t,300); mv[...,0]=V if t else 0; cx=(xx+19*t)%58; al=np.clip(6.5-np.abs(cx-29),0,1)*(yy>60); f=koy(f,np.full((H,W,3),(52,44,37),'f4')+(9*np.cos((cx-29)*.5))[...,None],al,(-19,0),.25)
        elif a=='acik-duvar':
            V=12.; g=222+7*np.sin((xx+V*t)/190)+5*np.cos(yy/120)+.6*gren[30:30+H,int(V*t):int(V*t)+W]; f=np.dstack([g,g*.985,g*.95]); mv[...,0]=V if t else 0; f=koy(f,kay(A['fsr4_k'],360,170)*.8,omuz(250,262,130),(0,0))
        elif a=='tavan':
            V=-17.; f=kay(A['waw_koyu'],420,420+V*(t-4))*.9; mv[...,1]=V if t else 0; f=koy(f,kay(A['scooter_k'],320,170)*.7,poli([(360,400),(452,236),(486,214),(520,232),(660,330),(660,400)]),(0,0),.1)
        elif a=='simsek':
            V=9.; f=kay(A['bilimkurgu'],520+V*t,300)*.8; mv[...,0]=V if t else 0; f=koy(f,kay(A['tombraider_k'],260,150)*.55,kosucu(360,226,170,.7),(0,0)); f=f*(1.9 if t==5 else 1.25 if t==6 else 1.)+(14 if t==5 else 0)
        else:                                    # kamera doner, durur, yine doner
            V=[0,15,15,0,0,0,-11,-11,-11,0][t]; cam+=V; f=kay(A['alien'],520+cam,230)*.85; mv[...,0]=V if t else 0; f=koy(f,kay(A['motosiklet_k'],420,200)*.6,omuz(420,262,128),(0,0))
        yaz(f,mv,dep,kat)
json.dump(dict(ad=ad,L=L,iz=[0,1,2,3,4,5,6,7,8,9],isik={'8':[5,6,7,8]},duragan=[]),open(out+'.json','w')); o.close(); K.close(); print(ad)
