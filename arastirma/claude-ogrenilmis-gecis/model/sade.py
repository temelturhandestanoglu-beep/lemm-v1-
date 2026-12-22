"""Sade birleştirme: iki geçişi sırayla ölçen hızlı yöntemin ekran kuralı. Eğitim yok, NumPy ve OpenCV yeter.

Her karede ağ bir kez çalışır (çift kare 1. geçiş, tek kare 2. geçiş). Ekran:

    x + taze + doldurulmuş + (1 - T) * 0.6 * (taze - eski)

taze        bu karede ölçülen katkı (ağ çıktısı - ağ girdisi)
doldurulmuş diğer geçişin önceki kareden taşınan katkısı. Güvenilmeyen yerde (T küçük) çevresindeki güvenilir değerlerden doldurulur
eski        aynı geçişin iki kare önceki katkısı, aynı kuralla taşınmış ve doldurulmuş
T           0-1 güven. Mochi'nin il.comp dosyasındaki renk, parlaklık ve hareket sınamalarının NumPy karşılığı

Güven 1 iken yalnız x + taze + taşınan kalır. Ekran dengeleyicisi, kazançla tahmin ve ek geçmiş tamponu yoktur.
Ekran sonucu ağa veya geçmişe geri verilmez. Değerler 0-255 kod, katkılar işaretli.

0.6 katsayısı ve (taze - eski) seçimi yalnız eğitim dizilerinde tarandı. Ortak beş kaynak seçimde kullanılmadı.
Üründeki derinlik sınaması burada yok. Gerçek shader sürümü ayrıca ölçüldü (README)."""
import numpy as np,cv2
LW=np.array([.2126,.7152,.0722],np.float32); PAY=.6
def _s(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def tasi(im,mx,my,kenar): return cv2.remap(im,mx,my,cv2.INTER_LINEAR,borderMode=kenar,borderValue=0)
def hazirla(x,x_on,mv,mv_on,yuvalar,ayri=False):
    """x, x_on: bu ve önceki kare. mv: geriye hareket (önceki yer = piksel + mv). mv_on: önceki karenin hareketi veya None.
    yuvalar: önceki karede saklanan katkılar. Döner: taşınmış ve doldurulmuş katkılar, T.
    ayri=True: ayrıca yalnız hareket vektörü güveni, parlaklık uyumsuzluğu ve ekran içinde mi (yeni_yuzey.py için)."""
    x,x_on,mv=[np.asarray(a,np.float32) for a in(x,x_on,mv)]; h,w=x.shape[:2]; yy,xx=np.mgrid[:h,:w].astype(np.float32); mx,my=xx+mv[...,0],yy+mv[...,1]
    icte=(mx>=-.5)&(mx<=w-.5)&(my>=-.5)&(my<=h-.5); K=cv2.BORDER_REPLICATE; b,p=x/255,x_on/255; pq=tasi(p,mx,my,K)
    lb,lp=cv2.blur(b@LW,(3,3)),cv2.blur(p@LW,(3,3)); em,es=np.abs(lb-tasi(lp,mx,my,K)),np.abs(lb-lp); dur=_s(0.,.03,em-es)[...,None]          # HUD: hareketle değil yerinde kalan
    k=np.ones((3,3),'u1'); kenar=(cv2.dilate(b,k)-cv2.erode(b,k))@LW; renk=np.abs(b-(pq+(p-pq)*dur)).max(-1); T=1-np.maximum(_s(.025,.10,np.minimum(es,em)),_s(.04,.15,renk-.18*kenar))
    hiz=np.hypot(mv[...,0],mv[...,1]); q=cv2.remap(mv,mx,my,cv2.INTER_NEAREST,borderMode=K); fark=np.hypot(q[...,0]-mv[...,0],q[...,1]-mv[...,1])
    if mv_on is not None: q=cv2.remap(np.asarray(mv_on,np.float32),mx,my,cv2.INTER_NEAREST,borderMode=K); fark=np.minimum(fark,np.hypot(q[...,0]-mv[...,0],q[...,1]-mv[...,1]))
    d=dur[...,0]; Tv=1-(1-d)*_s(.5+.05*hiz,2+.15*hiz,fark); T=np.minimum(T,Tv); T=(T*np.where(icte,1.,d>0)).astype(np.float32); n=0
    while n<6 and (h>>(n+1))>=3 and (w>>(n+1))>=3 and (h>>n)%2==0 and (w>>n)%2==0: n+=1
    ku=lambda a:cv2.resize(a,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA); bu=lambda a:cv2.resize(a,(w,h),interpolation=cv2.INTER_LINEAR); W=[T]
    for _ in range(n): W.append(ku(W[-1]))
    U=[None]+[bu(a)[...,None] for a in W[1:]]; cik=[]
    for v in yuvalar:
        v=np.asarray(v,np.float32); m=tasi(v,mx,my,cv2.BORDER_CONSTANT); m=m+(v-m)*dur; P=[m*T[...,None]]
        for _ in range(n): P.append(ku(P[-1]))
        e=bu(P[n])/np.maximum(U[n],1e-4)
        for s in range(n-1,0,-1): e=bu(P[s])+(1-U[s])*e
        cik.append((e+(m-e)*T[...,None]).astype(np.float32))
    return (cik,T,Tv.astype(np.float32),np.minimum(em,es),icte|(d>0)) if ayri else (cik,T)
class Sade:
    """Kare kare kullanım. ag(girdi, gecis) -> ağ çıktısı (0-255), gecis 1 veya 2. Her geçişin zamansal geçmişini ag kendisi tutar.

        s = Sade(); ekran = s.kare(x, mv, ag)        # sıfırlamada s = Sade()

    İkinci geçişin girdisi x + doldurulmuş A'dır. Yani bozuk A ağa verilmez, çevresinden gelen A verilir. Üründe de böyledir."""
    def __init__(self,sapma=False): self.t=0; self.x=self.mv=None; self.y=None; self.sapma=sapma   # True: gerçek shader'daki ek kural (repair'in "disagreement" kısmı)
    def kare(self,x,mv,ag):
        x=np.asarray(x,np.float32); mv=np.asarray(mv,np.float32)
        if self.t==0: A=ag(x,1)-x; g=np.clip(x+A,0,255); B=ag(g,2)-g; self.y=[A,B]; o=x+A+B
        else:
            (A,B),T=hazirla(x,self.x,mv,self.mv,self.y); T=T[...,None]
            if self.t%2==0: f=ag(x,1)-x; eski,diger=A,B; self.y=[f,B]
            else: g=np.clip(x+A,0,255); f=ag(g,2)-g; eski,diger=B,A; self.y=[A,f]
            pay=1-T
            if self.sapma:   # aynı geçişin yeni ölçümü eskisinden belirgin ayrıldıysa, güven tam olsa da farkın bir payı eksik geçişe eklenir
                n=lambda a:np.sqrt((a*a).sum(-1,keepdims=True))/255; d=n(eski-f); pay=np.maximum(pay,.65*_s(.012,.075,d)*_s(.3,1.1,d/(.006+np.maximum(n(eski),n(f)))))
            o=x+f+diger+pay*PAY*(f-eski)
        self.x,self.mv,self.t=x,mv,self.t+1; return np.clip(o,0,255)
