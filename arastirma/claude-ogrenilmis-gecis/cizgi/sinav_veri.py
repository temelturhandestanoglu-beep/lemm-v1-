"""sinav_veri.py CIKTI : 10 gorulmemis sahne x 10 kare (640x384). Kaynaklar bugunku ayarlamada kullanilmadi. Katman haritasi ayri dosyaya (.kat).
dur | gren+koyu nesne | titrek(jitter) | 3.sahis donus | hizli nesne+cit | silah+blok vektor | parcacik (vektorsuz) | isik ac/kapa | ileri yuruyus | cok koyu hizli donus"""
import sys,json,numpy as np,cv2; sys.path.insert(0,'/home/claude/iz/egitim'); import veri2 as v
cv2.setNumThreads(2); W,H,L=640,384,10; out=sys.argv[1]; r=np.random.default_rng(20261223); no={b[0]:a for a,b in v.KAY.items()}; yy,xx=np.mgrid[:H,:W].astype('f4')
def im(ad,en=1900): a=v.oku(no[ad]); return cv2.resize(a,(en,int(a.shape[0]*en/a.shape[1])),interpolation=cv2.INTER_AREA).astype('f4')
def kay(a,x,y,oz=1.,jx=0.,jy=0.): return cv2.warpAffine(a,np.float32([[oz,0,x+jx],[0,oz,y+jy]]),(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT)
def figur(cx,cy,b,duz=0.):          # ucuncu sahis karakter: kafa, govde, kollar, bacaklar (yumusak kenarli maske)
    S=4; m=np.zeros((H*S,W*S),'u1'); p=lambda x,y:(int((cx+x*b)*S),int((cy+y*b)*S)); z=lambda q:int(max(1,q*b*S))
    cv2.ellipse(m,p(0,-.78),(z(.17),z(.21)),0,0,360,255,-1); cv2.fillPoly(m,[np.array([p(-.32,-.52),p(.32,-.52),p(.26,.15),p(-.26,.15)])],255)
    for s in(-1,1): cv2.line(m,p(.3*s,-.46),p(.46*s,-.02+duz*s),255,z(.13)); cv2.line(m,p(.14*s,.1),p(.2*s,.95-duz*s),255,z(.17))
    return cv2.resize(m,(W,H),interpolation=cv2.INTER_AREA).astype('f4')/255
def cit(cx,ac=26,kal=5): d=(xx-cx+.35*yy)%ac; return np.clip(kal/2+.5-np.abs(d-ac/2),0,1)*(np.abs(xx-cx-60)<150)
def silah(bob): 
    S=4; m=np.zeros((H*S,W*S),'u1'); q=np.array([[330,400],[372,262],[398,232],[430,226],[446,250],[470,300],[640,360],[640,420]])+[0,bob]; cv2.fillPoly(m,[(q*S).astype(int)],255); cv2.rectangle(m,(int(398*S),int((205+bob)*S)),(int(410*S),int((240+bob)*S)),255,-1); return cv2.resize(m,(W,H),interpolation=cv2.INTER_AREA).astype('f4')/255
hal=v.hal; ad=['dur','gren-koyu','titrek','3sahis-donus','hizli-cit','silah-blok','parcacik','isik','ileri','cok-koyu']
A=dict(neon=im('neon'),lamba=im('lamba'),sponza=im('sponza'),orman=im('orman'),satranc=im('satranc'),wr=im('waw_renk'),mermer=im('mermer'),kemer=im('kemer'),witcher=im('witcher3'),gemi=im('gemi'),mot=im('motosiklet',1100),araba=im('araba',1100),tr=im('tombraider',1100),sc=im('scooter',1100))
o=open(out,'wb'); K=open(out+'.kat','wb')
def yaz(f,mv,dep,kat): q=np.dstack([np.rint(f.clip(0,255)).astype('u1'),np.full((H,W),255,'u1')]).tobytes(); o.write(q); o.write(q); o.write(mv.astype('<f2').tobytes()); o.write(dep.astype('<f4').tobytes()); K.write(kat.astype('u1').tobytes())
par=[(r.uniform(0,W),r.uniform(0,H),r.uniform(-14,14),r.uniform(-20,-4),r.uniform(1.2,3.5)) for _ in range(70)]
for i,a in enumerate(ad):
    for t in range(L):
        mv=np.zeros((H,W,2),'f4'); dep=np.full((H,W),.7,'f4'); kat=np.zeros((H,W),'u1'); g=lambda c,al,V,d=.2,n=1:None
        def kat_ekle(f,tx,al,V,n=1,d=.2):
            f=f*(1-al[...,None])+tx*al[...,None]; k=al>.5; mv[k]=(-np.array(V)) if t else 0; dep[k]=d; kat[k]=n; return f
        ar=np.zeros(2)
        if a=='dur': f=kay(A['neon'],620,300)
        elif a=='gren-koyu':
            f=kay(A['lamba'],500,260)*.38; c=140+21*t; f=kat_ekle(f,kay(A['tr'],300-21*t,120)*.33,figur(c,230,150,.05*np.sin(t)),(21,0)); f=f+r.normal(0,3.,(H,W,1))
        elif a=='titrek':
            j=(hal(t%8+1,2)-.5,hal(t%8+1,3)-.5); f=kay(A['sponza'],560,280,1.,*j); al=np.roll(figur(420,240,130),0); f=kat_ekle(f,kay(A['mot'],200,150,1.,*j),al,(0,0))
        elif a=='3sahis-donus':
            V=-58.; f=kay(A['orman'],1000+(-V)*(t-5),260); mv[:]=(-V,0) if t else 0; mv[...,0]=(58. if t else 0); f=kat_ekle(f,kay(A['araba'],240,170),figur(300,235,165,.06*np.sin(1.3*t)),(0,0))
        elif a=='hizli-cit':
            f=kay(A['satranc'],600,300); f=kat_ekle(f,kay(A['sc'],200-26*t,140),figur(110+26*t,240,140,.08*np.sin(t)),(26,0)); f=kat_ekle(f,np.full((H,W,3),70.,'f4'),cit(470-9*t),(-9,0),2,.15)
        elif a=='silah-blok':
            V=31.; f=kay(A['wr'],420+V*t,320); mv[...,0]=-(-V) if t else 0; bob=3*np.sin(.9*t); f=kat_ekle(f,kay(A['mot'],100,300-bob)*.6,silah(bob),(0,3*(np.sin(.9*t)-np.sin(.9*(t-1)))),1,.1)
            if t: b=cv2.resize(cv2.resize(mv,(W//8,H//8),interpolation=cv2.INTER_AREA)+r.normal(0,.8,(H//8,W//8,2)).astype('f4'),(W,H),interpolation=cv2.INTER_NEAREST); mv[:]=b
        elif a=='parcacik':
            f=kay(A['mermer'],520+7*t,330)*.7; mv[...,0]=7 if t else 0; P=np.zeros((H,W),'f4')
            for x,y,vx,vy,R in par: P+=np.exp(-((xx-(x+vx*t)%W)**2+(yy-(y+vy*t)%H)**2)/(2*R*R))
            du=cv2.GaussianBlur(np.roll(r.normal(0,1,(H,W)).astype('f4') if t==0 else du0,(-6,9),(0,1)),(0,0),1) if False else 0
            f=f+np.minimum(P,1.2)[...,None]*np.array([235,170,90],'f4')
        elif a=='isik':
            f=kay(A['kemer'],600+11*t,300)*.42; mv[...,0]=11 if t else 0; ac=t in(4,5,8); f=kat_ekle(f,kay(A['tr'],320,160)*.45,figur(420,245,140),(0,0))
            if ac: f=f*(1+2.6*np.exp(-((xx-250)**2+(yy-190)**2)/(2*120.**2)))[...,None]
        elif a=='ileri':
            z=.94**t; f=kay(A['witcher'],950-W*z/2,480-H*z/2,z); q=1/.94; mv[...,0]=(xx+.5-W/2)*(.94-1) if t else 0; mv[...,1]=(yy+.5-H/2)*(.94-1) if t else 0; f=kat_ekle(f,kay(A['mot'],260,150),figur(320,250,150,.07*np.sin(1.1*t)),(0,0))
        else:
            V=72.; f=kay(A['gemi'],1000-V*(t-5),360)*.16; mv[...,0]=-V if t else 0; f=kat_ekle(f,kay(A['araba'],420,210)*1.05,figur(330,260,190,.04*np.sin(t)),(0,0)); f=f+r.normal(0,.8,(H,W,1))
        yaz(f,mv,dep,kat)
json.dump(dict(ad=ad,L=L,olay=[],isik=''),open(out+'.json','w')); o.close(); K.close(); print(ad)
