"""genis_veri.py CIKTI : ayar sahneleri (sinav degil), 1440p'deki donuslere yakin genis seritler: 60, 80, 70 px/kare. genis-duvar | genis-doku | genis-nesne"""
import sys,json,numpy as np,cv2; sys.path[:0]=['/home/claude/iz/egitim','/home/claude/sade/cizgi','/home/claude/sade/stay/tests/motion']; import veri2 as v, stay_scenes as sokak
cv2.setNumThreads(1); W,H,L=640,384,10; out=sys.argv[1]; no={b[0]:a for a,b in v.KAY.items()}; yy,xx=np.mgrid[:H,:W].astype('f4')
def im(ad,en): a=v.oku(no[ad]); return cv2.resize(a,(en,int(a.shape[0]*en/a.shape[1])),interpolation=cv2.INTER_AREA if a.shape[1]>en else cv2.INTER_CUBIC).astype('f4')
kay=lambda a,x,y:cv2.warpAffine(a,np.float32([[1,0,x],[0,1,y]]),(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT)
def poli(*P):
    m=np.zeros((H*4,W*4),'u1'); [cv2.fillPoly(m,[np.round(np.float64(p)*4).astype(int)],255) for p in P]; return cv2.resize(m,(W,H),interpolation=cv2.INTER_AREA).astype('f4')/255
def insan(cx,cy,b): p=lambda *q:[(cx+x*b,cy+y*b) for x,y in q]; return poli([(cx+.3*b*np.cos(q),cy-.72*b+.34*b*np.sin(q)) for q in np.linspace(0,2*np.pi,40,False)],p((-.5,-.36),(-.2,-.46),(.2,-.46),(.5,-.36),(.62,1.2),(-.62,1.2)))
A=im('scooter',900),im('helmet',900),im('araba',900); r=np.random.default_rng(12); gr=cv2.GaussianBlur(r.normal(0,1,(H+40,W+1000)).astype('f4'),(0,0),1.)*1.8; ev=sokak.street(W,H,900,5).astype('f4'); arka=im('kemer',1500)
o=open(out,'wb'); K=open(out+'.kat','wb')
for a in('genis-duvar','genis-doku','genis-nesne'):
    for t in range(L):
        mv=np.zeros((H,W,2),'f4'); dep=np.full((H,W),.8,'f4')
        if a=='genis-duvar': V=60; g=133+18*np.sin((xx+V*t)/310)+9*np.cos(yy/150)+gr[10:10+H,V*t:V*t+W]; f=np.dstack([g*.95,g,g*1.04]); mv[...,0]=V if t else 0; al=insan(330,240,170); tx=kay(A[1],150,60)*1.25+20; u=(0,0)
        elif a=='genis-doku': V=80; f=kay(ev,20+V*t,40); mv[...,0]=V if t else 0; al=insan(300,250,160); tx=kay(A[0],200,120)*.5; u=(0,0)
        else: f=kay(arka,500,260)*.9; x=60+70*t; al=insan(x%760-60,240,150); tx=kay(A[2],300-70*t,150)*1.1; u=(-70,0) if t and (x%760)>70 else (0,0)
        k=al>.5; f=f*(1-al[...,None])+tx*al[...,None]; mv[k]=u; dep[k]=.2; q=np.dstack([np.rint(f.clip(0,255)).astype('u1'),np.full((H,W),255,'u1')]).tobytes(); o.write(q); o.write(q); o.write(mv.astype('<f2').tobytes()); o.write(dep.astype('<f4').tobytes()); K.write(k.astype('u1').tobytes())
json.dump(dict(ad=['genis-duvar','genis-doku','genis-nesne'],L=L,iz=[0,1,2],isik={},duragan=[]),open(out+'.json','w')); o.close(); K.close()
