"""kask_veri.py CIKTI : kullanicinin videosundaki kask kesiti (yerelde kalir) + koyu, neredeyse duz duvar. Kamera donuyor: kask ekranda sabit, duvar kare basina 45 / 90 / -60 piksel kayiyor. 640x384 pencere = 1440p olcegi."""
import sys,json,numpy as np,cv2; sys.path.insert(0,'/home/claude/iz/egitim'); import veri2 as v
cv2.setNumThreads(1); W,H,L=640,384,14; out=sys.argv[1]; rng=np.random.default_rng(5)
im=cv2.imread('/dev/shm/vid/x-03.png'); m=np.full(im.shape[:2],cv2.GC_BGD,'u1'); cv2.ellipse(m,(560,1180),(520,700),0,0,360,cv2.GC_PR_BGD,-1); cv2.ellipse(m,(590,850),(215,215),0,0,360,cv2.GC_FGD,-1); cv2.ellipse(m,(585,855),(245,245),0,0,360,cv2.GC_PR_FGD,18); cv2.fillPoly(m,[np.array([[230,1000],[330,880],[640,1200],[620,1600],[560,1900],[250,1900],[120,1500],[110,1150]])],cv2.GC_FGD)
bg,fg=np.zeros((1,65)),np.zeros((1,65)); cv2.grabCut(im,m,None,bg,fg,6,cv2.GC_INIT_WITH_MASK); k=((m==1)|(m==3)).astype('u1'); k=cv2.morphologyEx(k,cv2.MORPH_OPEN,np.ones((9,9),'u1')); n,l,s,_=cv2.connectedComponentsWithStats(k); k=(l==1+np.argmax(s[1:,4])).astype('u1'); k=cv2.morphologyEx(k,cv2.MORPH_CLOSE,np.ones((15,15),'u1'))
O=.62; ob=cv2.resize(cv2.cvtColor(im,cv2.COLOR_BGR2RGB),None,fx=O,fy=O,interpolation=cv2.INTER_AREA).astype('f4'); al=cv2.resize(k.astype('f4'),None,fx=O,fy=O,interpolation=cv2.INTER_AREA); al=np.clip((cv2.GaussianBlur(al,(0,0),1.)-.35)/.4,0,1)
def duvar():
    h,w=H+80,2600; g=cv2.resize(rng.normal(0,1,(h//40,w//40)).astype('f4'),(w,h),interpolation=cv2.INTER_CUBIC)*3+cv2.GaussianBlur(rng.normal(0,1,(h,w)).astype('f4'),(0,0),1.6)*5; x=np.arange(w,dtype='f4')[None]; a=np.array([58,36,31],'f4')*(1+.25*np.sin(x/410))[...,None]+g[...,None]*np.array([1,.8,.75],'f4')
    for q in range(0,w,170): a[:,q:q+3]*=.78; a[:,q+3:q+5]*=1.12
    for q in(90,250,390): a[q:q+2]*=.8
    return a.clip(0,255)
wk=v.oku({b[0]:a for a,b in v.KAY.items()}['waw_koyu']).astype('f4')*.42; wk=cv2.resize(wk,(2200,int(wk.shape[0]*2200/wk.shape[1])),interpolation=cv2.INTER_LINEAR)
yy,xx=np.mgrid[:H,:W].astype('f4'); D=duvar(); ad=['duvar45','duvar90','waw-60']
with open(out,'wb') as o:
    for i,(B,V) in enumerate(((D,45.3),(D,90.7),(wk,-60.4))):
        x0=B.shape[1]/2-W/2+V*L/2; y0=min(30,B.shape[0]-H-4)
        for t in range(L):
            f=cv2.warpAffine(B,np.array([[1.,0,x0-V*t],[0,1.,y0]],np.float32),(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT); mv=np.zeros((H,W,2),'f4'); mv[...,0]=-V if t else 0; dep=np.full((H,W),.7,'f4')
            c=np.array([165+1.3*t,-355+.6*t]); M=np.array([[1.,0,-c[0]+0],[0,1.,-c[1]]],np.float32); q=cv2.warpAffine(ob,np.array([[1.,0,-(c[0]-90)],[0,1.,-(c[1]+0)]],np.float32),(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP); a=cv2.warpAffine(al,np.array([[1.,0,-(c[0]-90)],[0,1.,-(c[1]+0)]],np.float32),(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)[...,None]
            f=f*(1-a)+q*a; kk=a[...,0]>.5; mv[kk]=(-1.3,-.6) if t else 0; dep[kk]=.2; f=np.rint((f+rng.normal(0,1.2,(H,W,1))).clip(0,255)).astype('u1'); z=np.dstack([f,np.full((H,W),255,'u1')]).tobytes(); o.write(z); o.write(z); o.write(mv.astype('<f2').tobytes()); o.write(dep.astype('<f4').tobytes())
json.dump(dict(ad=ad,L=L,olay=[],isik=''),open(out+'.json','w')); print(ad)
