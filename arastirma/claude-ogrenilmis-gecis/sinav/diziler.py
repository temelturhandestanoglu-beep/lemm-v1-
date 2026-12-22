"""Ortak sinavin 10 hareketli dizisi (S0 ve S1, beser kaynak). 640x384, dizi basina 10 kare, kare 3..9 puanlanir.

python diziler.py --kaynak KLASOR --cikti KLASOR [--kume S0 S1]

KLASOR icinde kaynaklar.json'daki dosya adlari beklenir. Eksik kaynakla baslayan dizi atlanir. Uretim sirasi ve rastgele sayilar
kaynaklara bagli oldugundan bes dosya da varsa butun diziler karma.json ile bayt bayt ayni cikar.
Cikti: KUME.npz  ad, x (dizi,kare,384,640,3 uint8 RGB), mv (dizi,kare,384,640,2 float16).
mv[t] geriye dogru: t karesindeki (px,py) pikselinin onceki karedeki yeri (px+mv_x, py+mv_y). mv[0] = 0.
Hareketler ve nesneler yapaydir. Oyun kaydi degildir. Bu bes kaynak egitimde ve secimde kullanilmaz."""
import numpy as np,cv2,sys,json,hashlib,argparse
from pathlib import Path
cv2.setNumThreads(1); W,H,L=640,384,10
BURA=Path(__file__).resolve().parent
SIRA=("witcher3","satranc","kar","alien","waw_renk")
def hal(i,b):
    f,r=1.,0.
    while i: f/=b; r+=f*(i%b); i//=b
    return r
def dizi(im,r,im2):
    h,w=im.shape[:2]; mn=min(w/W,h/H); oz=min(float(np.exp(r.uniform(np.log(.5),np.log(1.5)))),mn*.8); tur=r.random(); hz=r.choice([0,1.5,5,12],p=[.2,.3,.35,.15]); v=r.uniform(-hz,hz,2)*np.array([1,.45])
    mx,my=w-W*oz-4,h-H*oz-4; s=v*oz*(L-1)
    for d,m in((0,mx),(1,my)):
        if abs(s[d])>m*.95: v[d]*=m*.95/abs(s[d]); s[d]=v[d]*oz*(L-1)
    x0=r.uniform(max(0,-s[0]),min(mx,mx-s[0])); y0=r.uniform(max(0,-s[1]),min(my,my-s[1])); g=float(r.uniform(.8,1.35)); kz=float(r.uniform(.6,1.3)); renk=1+r.uniform(-.08,.08,3); jit=r.random()<.4; gren=float(r.choice([0,0,0,2.5,5])); hud=r.random()<.25; N=[]
    for _ in range(r.integers(0,4) if r.random()<.85 else 0):
        hv=r.choice([1,4,10]); ov=r.uniform(-hv,hv,2); du=r.integers(3,8) if r.random()<.3 else 99; R=r.uniform(16,64); N.append(dict(v=ov,d=du,p=np.array([r.uniform(.15,.85)*W,r.uniform(.2,.8)*H])-ov*min(du,L)/2,R=R,ty=r.integers(4),s=im2 if r.random()<.6 else im,o=(r.random(),r.random()),fl=r.random()<.5,k=r.uniform(.6,1.4,3)))
    F=[]; gr=np.random.default_rng(int(r.integers(1<<30))); yy,xx=np.mgrid[:H,:W].astype('f4')
    for t in range(L):
        j=np.array([hal(t%8+1,2)-.5,hal(t%8+1,3)-.5]) if jit else np.zeros(2)
        M=np.array([[oz,0,x0+(v[0]*t+j[0])*oz],[0,oz,y0+(v[1]*t+j[1])*oz]],np.float32); f=cv2.warpAffine(im,M,(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT).astype('f4'); mv=np.zeros((H,W,2),'f4'); mv[:]=v if t else 0; dep=np.full((H,W),.7,'f4')
        for q in N:
            tt=min(t,q['d']); c=q['p']+q['v']*tt-j; dx,dy=xx-c[0],yy-c[1]; R=q['R']; e=np.hypot(dx,dy*(1.3 if q['ty']==1 else .75))
            a=np.clip(R-e+.5,0,1) if q['ty']<2 else np.clip(1.2-np.abs((dx+dy*.3)%11-5.5),0,1)*(np.hypot(dx,dy)<R*1.3) if q['ty']==2 else np.clip(1.4-np.minimum(np.abs((dx+dy)%20-10),np.abs((dx-dy)%20-10)),0,1)*(np.abs(dx)<R*1.6)*(np.abs(dy)<R)
            S=q['s']; ox,oy=q['o'][0]*max(S.shape[1]-3.4*R,1),q['o'][1]*max(S.shape[0]-3.4*R,1); tx=cv2.warpAffine(S,np.array([[1.,0,ox-(c[0]-1.7*R)],[0,1.,oy-(c[1]-1.7*R)]],np.float32),(W,H),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT).astype('f4')*q['k']; tx=tx[...,::-1] if q['fl'] else tx
            f=f*(1-a[...,None])+tx*a[...,None]; k=a>.5; mv[k]=(-q['v'] if t<=q['d'] else 0*q['v']) if t else 0; dep[k]=.2
        f=255*np.clip(f/255*renk,0,1)**g*kz
        if gren: f=f+gr.standard_normal((H,W,1))*gren
        if hud:
            u=np.zeros((H,W),'u1'); cv2.putText(u,'120  AMMO 30/90',(24,H-24),cv2.FONT_HERSHEY_SIMPLEX,.7,255,2,cv2.LINE_AA); cv2.circle(u,(W//2,H//2),5,255,1,cv2.LINE_AA); u=u[...,None]/255.; f=f*(1-u)+np.array([230,228,220])*u
        F.append((np.rint(f.clip(0,255)).astype('u1'),mv,dep))
    return F
def oku(kl,ad):
    b=json.loads((BURA/"kaynaklar.json").read_text(encoding="utf8"))[ad]; p=Path(kl)/b["dosya"]
    if not p.exists(): return None
    if hashlib.sha256(p.read_bytes()).hexdigest()!=b["sha256"]: print("UYARI: dosya ozeti farkli",ad)
    k=b["kirp"]; im=cv2.cvtColor(cv2.imread(str(p)),cv2.COLOR_BGR2RGB); h,w=im.shape[:2]; return im[int(k[1]*h):int(k[3]*h),int(k[0]*w):int(k[2]*w)]
def uret(kume,kl):
    r=np.random.default_rng(900+int(kume[1:])); I={a:oku(kl,a) for a in SIRA}; ad,X,M=[],[],[]
    for i,a in enumerate(SIRA):
        im,im2=I[a],I[SIRA[(i+1)%5]]
        if im is None: print("atlandi",a,"(sonraki dizilerin rastgele sayilari degisir)"); continue
        if im2 is None: print("not:",a,"nesne dokusu eksik kaynaktan; yerine kendi goruntusu kullanildi, bayt esitligi beklenmez"); im2=im
        F=dizi(im,r,im2); ad.append(a); X.append(np.stack([f[0] for f in F])); M.append(np.stack([f[1] for f in F]).astype(np.float16))
    return ad,np.stack(X),np.stack(M)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("--kaynak",required=True); p.add_argument("--cikti",required=True); p.add_argument("--kume",nargs="+",default=["S0","S1"]); a=p.parse_args()
    K=json.loads((BURA/"karma.json").read_text(encoding="utf8")) if (BURA/"karma.json").exists() else {}; Path(a.cikti).mkdir(parents=True,exist_ok=True)
    for k in a.kume:
        ad,X,M=uret(k,a.kaynak); np.savez_compressed(Path(a.cikti)/(k+".npz"),ad=np.array(ad),x=X,mv=M)
        for i,n in enumerate(ad):
            h=dict(x=hashlib.sha256(X[i].tobytes()).hexdigest(),mv=hashlib.sha256(M[i].tobytes()).hexdigest()); d=K.get(k,{}).get(n); print(k,n,"ayni" if d==h else "FARKLI" if d else json.dumps(h))
