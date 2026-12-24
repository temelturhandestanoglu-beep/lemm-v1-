"""sinav_veri.py CIKTI : siyah geri alma sinavi. Duzeltme yazilirken hic bakilmamis kaynaklar, 640x384, 8 bit, 6 kare.
Karartma carpani oyundaki gece/ic mekan duzeyini taklit eder (sentetik; adiyla yazilir). Kareler depoya konmaz."""
import sys,json,numpy as np,cv2
out=sys.argv[1]; W,H,L=640,384,6
B='/home/claude/sade/kaynak/images/'; F='/home/claude/work/repo/external/FidelityFX-SDK'; T='/home/claude/work/repo/third_party/mochizuki/docs/ngx-verification/310.9.16/single-frame-images/'
oku=lambda p,k=1.:cv2.resize(cv2.imread(p),None,fx=k,fy=k,interpolation=cv2.INTER_AREA)[...,::-1].astype('f4')
kaydir=lambda im,x,y,ax,ay=0:[(im[y+ay*t:y+ay*t+H,x+ax*t:x+ax*t+W],np.broadcast_to(np.array([ax if t else 0,ay if t else 0],'f4'),(H,W,2))) for t in range(L)]
def puruz(h,w,s,tohum):
    r=np.random.default_rng(tohum); a=np.zeros((h,w),'f4')
    for k,g in ((3,.5),(7,.8),(17,1.),(41,1.2)): b=cv2.GaussianBlur(r.standard_normal((h,w)).astype('f4'),(0,0),k/2); a+=g*b/b.std()
    return s*a/a.std()
S={}
S['motor']=kaydir(oku(F+'-v2/Kits/FidelityFX/docs/techniques/media/denoiser/fsr-ray-regeneration-sample.png',.4),560,130,4,2)       # siyah motosiklet, parlak nesneler
S['gece-kale']=kaydir(oku(F+'/docs/techniques/media/super-resolution-temporal/fsr2-sample.jpg',.5)*.3,20,120,5)                   # x0,30
S['gece-orman']=kaydir(oku(B+'upsidedown.png')*.28,900,300,3)                                                                     # x0,28
S['yesil-bar']=kaydir(oku(B+'mv_wrong.png'),20,60,4,1)
S['gece-kopru']=kaydir(oku(T+'2560x1440_full.png')[:, :1270]*.22,300,200,4)  # x0,22
k=cv2.imread('/home/claude/hale/kare/Lemmylevni-Kareler/20261211-023819-renk/kare-000.png')[...,::-1].astype('f4'); S['waw-duraklat']=kaydir(k,560,20,0)
# parlak duvar onunde koyu kol; duvar yukari kayar, kol durur, 6 ile 34 kod
yy,xx=np.mgrid[0:H,0:W].astype('f4'); dv=np.clip(118+puruz(H+90,W,22,31),0,255)[...,None]*np.array([.93,1.,.97]); ku=puruz(H,W,1.,37); ke=(xx-(250+.5*yy-60*np.cos(yy/70.))); ic=np.clip(ke/1.5,0,1)[...,None]
g=(34-28*np.clip(ke/300.,0,1))*(1+.2*ku); kol=np.stack([g*1.1,g,g*.84],-1); c=[]
for t in range(L):
    mv=np.zeros((H,W,2),'f4'); mv[...,1]=np.where(ke>0,0,12 if t else 0); c.append((dv[12*t:12*t+H]*(1-ic)+np.clip(kol,0,70)*ic,mv))
S['kol-2']=c
# karanlik oda: iki lamba yanip soner, duvar durur
od=np.clip(7+puruz(H,W,2.4,41),1,None)[...,None]*np.array([.9,1.,1.12]); c=[]
for t in range(L):
    im=od.copy()
    for cx,cy,r,ac in ((140,120,26,t%2==0),(450,250,34,t in(1,2,5))):
        u=np.hypot(xx-cx,yy-cy); im=im+ac*(np.clip(r-u,0,1)[...,None]*np.array([200.,190,150])+ (18*np.exp(-u/60.))[...,None]*np.array([1.,.95,.8]))
    c.append((im,np.zeros((H,W,2),'f4')))
S['yanip-sonen']=c
o=open(out,'wb')
for a in S:
    for im,mv in S[a]:
        im=np.clip(np.rint(im),0,255).astype('u1'); p=np.dstack([im,np.full((H,W),255,'u1')]).tobytes(); o.write(p); o.write(p); o.write(mv.astype('<f2').tobytes()); o.write(np.full((H,W),.5,'<f4').tobytes())
o.close(); json.dump(dict(ad=list(S),W=W,H=H,L=L),open(out+'.json','w')); print(list(S))
