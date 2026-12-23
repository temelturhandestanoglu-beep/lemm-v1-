"""cronos_veri.py CIKTI [ad,ad]: Cronos'taki yolun kosullari. Onceki sinavlarda OLMAYAN uc sey: kamera titretmesi (jitter, TAA oncesi ham kare), kenar yumusatmasiz ornekleme, her karede degisen gren.
Kaynak 3 kat olcude cizilir, her piksel titretilmis yerinden TEK noktadan okunur. Hareket vektoru titretmeyi icermez (UE). .kat: figur maskesi. .json: kamera yolu"""
import sys,json,numpy as np,cv2
sys.path[:0]=['/home/claude/renk']; from kaynak import oku
W,H,L,S=640,384,12,3; W3,H3=W*S,H*S; out=sys.argv[1]; TUM=['c-duz','c-doku','c-acik','c-koridor','c-fener']; ad=sys.argv[2].split(',') if len(sys.argv)>2 else TUM; cv2.setNumThreads(2)
def halton(i,b):
    f,r=1.,0.
    while i>0: f/=b; r+=f*(i%b); i//=b
    return r
JIT=[(halton(i+1,2)-.5,halton(i+1,3)-.5) for i in range(16)]
yy,xx=np.mgrid[:H3,:W3].astype('f4'); rg=np.random.default_rng(2077)
def buyuk(ad,g): a=oku(ad); return cv2.resize(a,(g,int(a.shape[0]*g/a.shape[1])),interpolation=cv2.INTER_CUBIC).clip(0,255)
def pen(a,x,y): return cv2.warpAffine(a,np.float32([[1,0,x*S],[0,1,y*S]]),(W3,H3),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT)
GW,GH=W3+2400,H3+400; leke=cv2.resize(rg.normal(0,1,(9,34)).astype('f4'),(GW,GH),interpolation=cv2.INTER_CUBIC); ince=cv2.GaussianBlur(rg.normal(0,1,(GH,GW)).astype('f4'),(0,0),2.4)*7.; panel=np.where((np.arange(GW)%540<7)[None,:]|(np.arange(GH)%420<7)[:,None],-14,0).astype('f4')
def duvar(t0,c,l,g,p=0.): q=t0+l*leke+g*ince+p*panel; return np.dstack([q*k for k in c]).astype('f4')
def poli(*P):
    m=np.zeros((H3,W3),'u1')
    for p in P: cv2.fillPoly(m,[np.round(np.float64(p)*S).astype(int)],1)
    return m
def yuvar(cx,cy,rx,ry): return [(cx+rx*np.cos(q),cy+ry*np.sin(q)) for q in np.linspace(0,2*np.pi,60,False)]
def omuz(cx,cy,b): p=lambda *q:[(cx+x*b,cy+y*b) for x,y in q]; return poli(yuvar(cx,cy-.62*b,.36*b,.38*b),p((-.5,-.3),(-.28,-.42),(.3,-.42),(.52,-.28),(.7,.9),(-.7,.9)))
def kisi(cx,cy,b,f): p=lambda *q:[(cx+x*b,cy+y*b) for x,y in q]; s=np.sin(f); return poli(yuvar(cx+.1*b,cy-.8*b,.13*b,.16*b),p((-.12,-.62),(.2,-.6),(.12,.08),(-.18,.06)),p((-.12,0),(.08,0),(.36*s+.02,.52),(.36*s-.14,.5)),p((.36*s-.12,.46),(.36*s+.02,.48),(.5*s-.16,.96),(.5*s-.28,.92)),p((-.08,0),(.12,0),(-.3*s+.14,.5),(-.3*s,.52)),p((-.3*s,.46),(-.3*s+.14,.46),(-.44*s+.1,.98),(-.44*s-.04,.98)))
B={'c-duz':duvar(74,(.98,1.03,.95),7,1.,.35),'c-doku':buyuk('waw_koyu',3000)*1.15,'c-acik':duvar(158,(1.02,1.,.94),6,.8,.6),'c-koridor':buyuk('alien',3000),'c-fener':duvar(120,(1.,.98,.9),9,1.3,1.)}
T={'c-duz':('helmet',.55),'c-doku':('motosiklet',.5),'c-acik':('scooter',.6),'c-koridor':('helmet',.6),'c-fener':('motor',.5)}
FIG={k:buyuk(v[0],2600)*v[1] for k,v in T.items()}
YOL={'c-duz':[(0,0),(6,0),(14,0),(22,1),(28,1),(30,0),(26,-1),(20,-1),(27,0),(31,0),(24,1),(18,0)],'c-doku':[(0,0),(-5,1),(-11,2),(-17,2),(-22,1),(-24,0),(-20,-1),(-14,-1),(-19,0),(-23,1),(-18,1),(-12,0)],
 'c-acik':[(0,0),(9,0),(17,0),(19,1),(10,1),(-6,0),(-16,-1),(-20,0),(-12,0),(5,0),(16,1),(22,0)],'c-koridor':[(0,0),(4,0),(8,0),(12,0),(14,0),(14,0),(12,0),(9,0),(12,0),(15,0),(13,0),(10,0)],'c-fener':[(0,0),(8,0),(15,1),(21,1),(25,0),(23,0),(18,-1),(22,0),(26,1),(24,1),(17,0),(12,0)]}
o=open(out,'wb'); K=open(out+'.kat','wb'); jit=[]
for a in ad:
    cx,cy=(260.,40.) if a in('c-duz','c-acik','c-fener') else (330.,60.)
    if a=='c-doku': cx=560.
    for t in range(L):
        vx,vy=YOL[a][t]; cx+=vx; cy+=vy; f=pen(B[a],cx,cy); mv=np.zeros((H3,W3,2),'f4'); mv[...,0],mv[...,1]=(vx,vy) if t else (0,0); dep=np.full((H3,W3),.75,'f4'); kat=np.zeros((H3,W3),'u1')
        if a=='c-koridor':
            v=-17; m=kisi(560+v*t,230,120,1.1*t)>0; f[m]=(pen(FIG['c-duz'],500-v*t,200)*1.1)[m]; mv[m]=(-v,0) if t else 0; dep[m]=.45; kat[m]=2
        if a in('c-fener','c-doku'): r=((xx/S-330)/250)**2+((yy/S-170)/190)**2; f=f*(.28+.95*np.exp(-r))[...,None]       # fener: isik kamerayla doner, duvar altindan kayar
        s=1.2*np.sin(.7*t); m=omuz(300,262+s,150)>0; g=pen(FIG[a],210,150-s); f[m]=g[m]; mv[m]=(0,-(s-1.2*np.sin(.7*(t-1)))) if t else 0; dep[m]=.2; kat[m]=1
        jx,jy=JIT[t%16]; ix=np.clip(np.floor((np.arange(W)+.5+jx)*S).astype(int),0,W3-1); iy=np.clip(np.floor((np.arange(H)+.5+jy)*S).astype(int),0,H3-1); q=lambda z:z[iy][:,ix]
        c=q(f); n=rg.normal(0,1,(H,W,1)).astype('f4')*(1.1+.008*c.mean(-1,keepdims=True)); c=np.rint((c+n).clip(0,255)).astype('u1'); p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); o.write(p); o.write(p); o.write(q(mv).astype('<f2').tobytes()); o.write(q(dep).astype('<f4').tobytes()); K.write(q(kat).tobytes())
json.dump(dict(ad=ad,W=W,H=H,L=L,yol={a:YOL[a] for a in ad},jit=JIT[:L]),open(out+'.json','w')); print(ad)
