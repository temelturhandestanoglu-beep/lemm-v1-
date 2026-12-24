"""genel_gercek.py CIKTI : genel sinav, gercek resimler: alti oyun resminden yeni kesitler (hizi degisen kaydirma, dogru vektor) ve depo sahibinin World at War'da art arda kaydettigi
iki kesit (gri kayit; vektoru yogun akisla burada hesaplanir, oyunda modun yaptigi gibi). 8 bit, derinliksiz, 8 sahne x 8 kare. World at War kareleri yalniz yerelde."""
import sys,json,numpy as np,cv2
out=sys.argv[1]; W,H,L=640,384,8; I='/home/claude/sade/kaynak/images/'; D='/home/claude/src112/third_party/mochizuki/docs/ngx-verification/310.9.16/renodx-style-stack/'; Q='/home/claude/hale/kare/Lemmylevni-Kareler/'
A=lambda f,s=1.:(lambda a:a if s==1 else cv2.resize(a,None,fx=s,fy=s,interpolation=cv2.INTER_AREA if s<1 else cv2.INTER_CUBIC))(cv2.imread(f)[...,::-1])
HIZ=[0,5,11,17,21,16,9,4]
M='/home/claude/src112/external/FidelityFX-SDK-v2/docs/samples/media/'
S={'r-lamba':(lambda:A(M+'luma-preserving-mapper/NoLPM.png',.5),500,120,1),'r-kivilcim':(lambda:A(M+'super-resolution/fsr3-sample.jpg',.6),850,290,-1),'r-gecis':(lambda:A(M+'parallel-sort/parallel-sort.jpg',.6),700,250,-1),'r-koridor':(lambda:A(M+'brixelizergi/sample.png',.6),580,180,1),'r-sokak':(lambda:A(I+'cas.png')[:,820:],20,250,1),'r-menu':(lambda:A(I+'banishers.png'),70,330,1)}
G={'r-silah':('20261211-023713-derinlik',4,560,320),'r-ates':('20261211-023713-derinlik',15,60,170)}
o=open(out,'wb'); K=open(out+'.kat','wb'); yol={}
def yaz(c,mv):
    p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); o.write(p); o.write(p); o.write(mv.astype('<f2').tobytes()); o.write(np.full((H,W),.5,'<f4').tobytes()); K.write(np.zeros((H,W),'u1').tobytes())
for ad,(f,x,y,yon) in S.items():
    a=f(); x=int(np.clip(x,0,a.shape[1]-W)); y=int(np.clip(y,0,a.shape[0]-H)); yol[ad]=[]
    for t in range(L):
        e=x; x=int(np.clip(x+yon*HIZ[t],0,a.shape[1]-W)); mv=np.zeros((H,W,2),'f4'); mv[...,0]=x-e; yaz(a[y:y+H,x:x+W],mv); yol[ad].append((x-e,0))
dis=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
for ad,(d,b,x,y) in G.items():
    F=[cv2.imread(f'{Q}{d}/kare-{b+t:03d}.png') for t in range(-1,L)]; yol[ad]=[(0,0)]*L
    for t in range(L): u=dis.calc(cv2.cvtColor(F[t+1],cv2.COLOR_BGR2GRAY),cv2.cvtColor(F[t],cv2.COLOR_BGR2GRAY),None); yaz(F[t+1][y:y+H,x:x+W],u[y:y+H,x:x+W] if t else np.zeros((H,W,2)))
o.close(); K.close(); ad=[*S,*G]; json.dump(dict(ad=ad,W=W,H=H,L=L,yol=yol,iz=list(range(len(ad))),isik={}),open(out+'.json','w')); print(ad)
