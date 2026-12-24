"""sinav2_veri.py CIKTI : ikinci sinav. Rampa (0-15,6 kod) secildikten sonra, hic bakilmamis alti sahne. 640x384, 8 bit, 6 kare."""
import sys,json,numpy as np,cv2
out=sys.argv[1]; W,H,L=640,384,6
B='/home/claude/sade/kaynak/images/'; F='/home/claude/work/repo/external/FidelityFX-SDK'; T='/home/claude/work/repo/third_party/mochizuki/docs/ngx-verification/310.9.16/single-frame-images/'
oku=lambda p,k=1.:cv2.resize(cv2.imread(p),None,fx=k,fy=k,interpolation=cv2.INTER_AREA if k<1 else cv2.INTER_CUBIC)[...,::-1].astype('f4')
kaydir=lambda im,x,y,ax,ay=0:[(im[y+ay*t:y+ay*t+H,x+ax*t:x+ax*t+W],np.broadcast_to(np.array([ax if t else 0,ay if t else 0],'f4'),(H,W,2))) for t in range(L)]
S={}
S['sponza-gece']=kaydir(oku(F+'/docs/techniques/media/super-resolution-temporal/fsr3-sample.jpg',.75)*.35,1230,560,4)
S['talos-gece']=kaydir(oku(B+'talos.png')*.12,1100,420,3,1)
S['yuz-gece']=kaydir(oku(T+'1920x1080_face.png',1.)[:, :718]*.22,40,190,2)
S['kabin-gece']=kaydir(oku(B+'christmas.png')*.3,100,420,4)
yy,xx=np.mgrid[0:H,0:W].astype('f4'); r=np.random.default_rng(77); c=[]
# koyu kol (4 ile 16 kod, ince kumas), onunden hizla parlak cisim gecer
ku=cv2.GaussianBlur(r.standard_normal((H,W)).astype('f4'),(0,0),1.2); ku/=ku.std(); kol=(4+12*xx/W)*(1+.1*ku)
for t in range(L):
    m=np.clip(38-np.hypot(xx-(90+46*t),yy-(300-28*t)),0,1)[...,None]; mv=np.zeros((H,W,2),'f4')
    if t: mv[m[...,0]>.5]=(-46,28)
    c.append((kol[...,None]*np.array([1.08,1.,.88])*(1-m)+m*np.array([225.,205,160]),mv))
S['kol-3']=c
# gece gogu: 2 ile 20 kod duz gecis (8 bitte titretilmis), ay; kamera kayar
c=[]
for t in range(L):
    gy=(yy+2*t)/(H+12); im=(2+18*gy)[...,None]*np.array([.7,.95,1.45]); im=im+r.uniform(-.5,.5,(H,W,1)); m=np.clip(24-np.hypot(xx-420,yy-(110-2*t)),0,1)[...,None]
    c.append((im*(1-m)+m*235,np.broadcast_to(np.array([0,2 if t else 0],'f4'),(H,W,2))))
S['gece-gogu']=c
o=open(out,'wb')
for a in S:
    for im,mv in S[a]:
        im=np.clip(np.rint(im),0,255).astype('u1'); p=np.dstack([im,np.full((H,W),255,'u1')]).tobytes(); o.write(p); o.write(p); o.write(mv.astype('<f2').tobytes()); o.write(np.full((H,W),.5,'<f4').tobytes())
o.close(); json.dump(dict(ad=list(S),W=W,H=H,L=L),open(out+'.json','w')); print(list(S))
