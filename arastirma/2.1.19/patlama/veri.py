"""veri.py CIKTI RESIM : ayni kamera, ayni gren, iki sahne: 0 efektsiz, 1 patlama (10-17. kareler: beyaz parlama, bulaniklik, kirmizi karartma, sarsinti; 18'de birden biter). Eski oyun yolu: SDR, derinliksiz.
Ayrica CIKTI-k: 18. kareden baslayan efektsiz bolum (gecmis tam orada sifirlanmis gibi)."""
import sys,numpy as np,cv2
sys.path[:0]=['/home/claude/renk']; from kaynak import oku
W,H,L,S=640,384,30,3; W3,H3=W*S,H*S; cv2.setNumThreads(2); out,ad=sys.argv[1:3]; rg=np.random.default_rng(7)
a=oku(ad); a=cv2.resize(a,(4200,int(a.shape[0]*4200/a.shape[1])),interpolation=cv2.INTER_CUBIC).clip(0,255).astype('f4')
gr=[rg.normal(0,1,(H,W,1)).astype('f4')*.6 for _ in range(L)]; yy,xx=np.mgrid[:H,:W].astype('f4')
kose=np.clip(((xx/W-.5)**2+(yy/H-.5)**2)*2,0,1)[...,None]
BEYAZ=dict(zip(range(10,18),(.55,.75,.55,.4,.3,.2,.12,.06))); BUL=dict(zip(range(10,18),(3,7,7,6,6,5,5,4))); SARS={10:(5,-3),11:(-7,4),12:(5,-2),13:(-4,2),14:(2,-1),15:(-1,0)}
def sahne(efekt):
    cx,cy=420.,60.; p=[]
    for t in range(L):
        v=np.float32((1,0) if t else (0,0)); s=SARS.get(t) if efekt else None; v=v+np.float32(s) if s else v; cx+=v[0]; cy+=v[1]
        f=cv2.warpAffine(a,np.float32([[1,0,cx*S],[0,1,cy*S]]),(W3,H3),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT); c=cv2.resize(f,(W,H),interpolation=cv2.INTER_AREA)
        if efekt and t in BUL: c=cv2.GaussianBlur(c,(0,0),BUL[t]); c=c*(1-kose*np.float32((.1,.6,.6))); c=c*(1-BEYAZ[t])+255*BEYAZ[t]
        c=np.rint((c+gr[t]).clip(0,255)).astype('u1'); q=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); mv=np.empty((H,W,2),'<f2'); mv[:]=v; p.append(q+q+mv.tobytes()+np.full((H,W),.75,'<f4').tobytes())
    return p
A,B=sahne(0),sahne(1)
# sarsinti toplami sifir: 18'den sonra iki sahnenin girdisi bit bit ayni olmali
assert all(A[t]==B[t] or t==18 for t in range(18,L)) , 'ayni degil'
assert A[18][:W*H*4]==B[18][:W*H*4]
open(out+'.bin','wb').write(b''.join(A+B)); open(out+'-k.bin','wb').write(b''.join(A[18:]))
im=lambda p:np.frombuffer(p[:W*H*4],'u1').reshape(H,W,4)[...,2::-1]
cv2.imwrite('girdi-%s.jpg'%ad,np.vstack([np.hstack([im(B[t]) for t in(9,11)]),np.hstack([im(B[t]) for t in(16,18)])]))
