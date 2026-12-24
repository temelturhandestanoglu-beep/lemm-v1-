"""gercek_veri.py RESIM CIKTI [kaba] : gercek oyun boyu resim (2560x1440, kendi keskinliginde) uzerinde kamera donusu + onde duran figur; ag cevabi yerine uydurma ama goruntuye bagli duzenleme (yalniz y1 ile yeni surumu karsilastirmak icin)"""
import sys,json,numpy as np,cv2
f,out=sys.argv[1:3]; kaba=len(sys.argv)>3; import os; W,H=map(int,os.environ.get('BOY','2560 1440').split()); L=7; rg=np.random.default_rng(23)
im=cv2.imread(f)[...,::-1]; im=im[45:]                      # pencere basligi disarida
im=cv2.copyMakeBorder(im,160,160,220,220,cv2.BORDER_REFLECT_101)
if im.shape[0]<H+200 or im.shape[1]<W+240: k=max((H+200)/im.shape[0],(W+240)/im.shape[1]); im=cv2.resize(im,None,fx=k,fy=k,interpolation=cv2.INTER_CUBIC)
fig=cv2.resize(cv2.imread('/home/claude/src112/external/FidelityFX-SDK-v2/docs/samples/media/hybrid-reflections/hybrid-reflections.png')[300:1300,500:1700,::-1],(1100,950),interpolation=cv2.INTER_AREA)
yy,xx=np.mgrid[0:H,0:W].astype('f4'); yol=[0,9,22,38,55,69,80]
K_=min(W/2560,H/1440); kucuk=float(os.environ.get('KUCUK','1'))
def maske(s):
    if kucuk<1: return sum(((xx-W*cx)/(210*K_*kucuk))**2+((yy-H*cy-s)/(330*K_*kucuk))**2<1 for cx,cy in((.2,.35),(.4,.6),(.55,.3),(.7,.7),(.85,.45),(.3,.8)))>0
    return ((xx-1330*K_)/(210*K_))**2+((yy-900*K_-s)/(330*K_))**2+.12*np.sin(xx/23.)*np.sin(yy/31.)<1
def duzen(c):   # c: 0..1 ; gecislerin duzenlemesi: ton + yerel karsitlik
    b=cv2.GaussianBlur(c,(0,0),14); k=cv2.GaussianBlur(c,(0,0),1.6); l=(c@np.float32((.2126,.7152,.0722)))[...,None]
    e=.10*np.sin(3.1*l)*(c-.35*l)*np.float32((1.06,1.,.9))-.035*(1-l)**4+.32*(c-b)+.22*(c-k); return .56*e,.44*e*np.float32((.97,1.,1.05))
fo=open(out+'.bin','wb'); ko=open(out+'.kayit','wb'); yas=np.full((H,W),9,'f4'); onceki=None; g=rg.normal(0,1.,(H,W,1)).astype('f4')
for t in range(L):
    x0=60+yol[t]; s=3*np.sin(.9*t); m=maske(s); c=im[120:120+H,x0:x0+W].astype('f4').copy(); q=np.zeros_like(c); fy,fx=int(400*K_),int(780*K_); fg=fig if K_==1 else cv2.resize(fig,None,fx=K_,fy=K_,interpolation=cv2.INTER_AREA); q[:]=np.float32((70,60,50)) if kucuk<1 else 0; q[fy:fy+fg.shape[0],fx:fx+fg.shape[1]]=fg if kucuk==1 else q[fy:fy+fg.shape[0],fx:fx+fg.shape[1]]; c[m]=(q[m]*.8+20); c=np.rint((c+np.roll(g,37*t,1)).clip(0,255)).astype('u1')
    v=yol[t]-yol[t-1] if t else 0; mv=np.zeros((H,W,2),'f4'); mv[...,0]=v; mv[m]=0
    if t:
        M=np.float32([[1,0,-v],[0,1,0]]); eski=cv2.warpAffine(yas,M,(W,H),borderValue=0); eskim=cv2.warpAffine(onceki.astype('f4'),M,(W,H))>.5; yas=np.where(m,np.where(onceki,yas+1,0),np.where(eskim|(xx>=W-v),0,eski+1))
    onceki=m; cc=c.astype('f4')/255; e0,e1=duzen(cc); olgun=(1-.5**(1+yas/2))[...,None]
    iz=cv2.GaussianBlur((np.abs(cv2.Laplacian(m.astype('f4'),cv2.CV_32F))>0).astype('f4'),(0,0),2.)*(yas<6); cizgi=np.zeros((H,W,1),'f4')
    if t:
        for d in range(1,4):
            if t-d>=0: cizgi[...,0]+=cv2.warpAffine(cv2.GaussianBlur((np.abs(cv2.Laplacian(maske(3*np.sin(.9*(t-d))).astype('f4'),cv2.CV_32F))>0).astype('f4'),(0,0),1.6),np.float32([[1,0,-(yol[t]-yol[t-d])],[0,1,0]]),(W,H))*(yas<5)
    n=rg.normal(0,.0012,(H//2,W//2,3)).astype('f4'); n=cv2.resize(n,(W,H),interpolation=cv2.INTER_LINEAR)
    if t==0: cevap=[cc+e0+n,cc+e0+e1+n]
    else: cevap=[cc+e0*olgun-.05*cizgi+n if t%2==0 else cc+(e0+e1)*olgun-.05*cizgi+n]
    for a in cevap: z=np.dstack([a,np.ones((H,W),'f4')]).clip(0,1).astype('<f2'); ko.write(z.tobytes())
    if kaba and t:   # tahmin edilen vektor: bloklu, figur kenarina tasar, titrer
        b=cv2.resize(mv,(W//16,H//16),interpolation=cv2.INTER_AREA); b+=rg.normal(0,.55,b.shape).astype('f4'); b=cv2.blur(b,(3,3)); mv=cv2.resize(b,(W,H),interpolation=cv2.INTER_LINEAR)
    p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); fo.write(p); fo.write(p); fo.write(mv.astype('<f2').tobytes()); fo.write(np.where(m,np.float32(.2),np.float32(.8)).astype('<f4').tobytes())
    if t==5: cv2.imwrite(out+'-5.jpg',cv2.resize(c[...,::-1],(960,540),interpolation=cv2.INTER_AREA))
json.dump(dict(ad=[f.split('/')[-1][:14]],W=W,H=H,L=L),open(out+'.bin.json','w')); print(out)
