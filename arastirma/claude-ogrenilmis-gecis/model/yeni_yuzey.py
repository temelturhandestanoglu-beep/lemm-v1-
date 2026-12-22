"""Sade + yeni yüzey modu. Eğitim yok (57 parametreli kazanç ChatGPT'nin large/gain.json dosyasından, sabit).

Oturmuş yüzeyde Sade ile aynı: iki geçiş sırayla ölçülür. Yeni açılan yüzeyde ilk HY kare her karede BİRİNCİ geçiş ölçülür:
  - tek karede de girdiye A eklenmez, ağ orada x görür
  - o yüzeyin ikinci yuva geçmişi de bir önceki karenin birinci geçiş görüntüsüdür (x_önceki + A)
  - B ölçülmez, tahmin edilir: çevreden doldurulan (sonra taşınan) B + A'nın değişiminin payı
  - yüzey oturunca B'nin geçmişi bu tahminle başlar, sıralı ölçüme geçilir
Kare başına ağ çağrısı bir. Geçiş yumuşaktır (3 piksel aralıklı 3x3 örnek). İnce çizgiler modu tetiklemez.

ag(girdi, gecis, gecmis) -> ağ çıktısı. gecmis ÖNCEKİ karenin koordinatlarındadır, ağ onu bu karenin hareketiyle hizalar (ürün böyle yapar).
Sıfırlamada gecmis None. Değerler 0-255 kod."""
import numpy as np,cv2
from sade import hazirla,_s
HY,HE,ADIM,OLGUN=4.,.67,3,45.
def olgun(y): return _s(HY-.5,HY+1.5,y)
def ort9(a):
    h,w=a.shape; yy,xx=np.mgrid[:h,:w]; return np.minimum(sum(a[np.clip(yy+ADIM*j,0,h-1),np.clip(xx+ADIM*i,0,w-1)] for j in(-1,0,1) for i in(-1,0,1))/(9*HE),1.).astype(np.float32)
def ayrinti(d,renk=.6): o=d.mean(-1,keepdims=True); return .6*o+renk*(d-o)
class YeniYuzey:
    def __init__(self,tahmin="F",kazanc=None,renk=.6): self.t=0; self.x=self.mv=self.S=self.yas=None; self.tahmin,self.kazanc,self.renk=tahmin,kazanc,renk
    def kare(self,x,mv,ag):
        x=np.asarray(x,np.float32); mv=np.asarray(mv,np.float32); h,w=x.shape[:2]; kirp=lambda a:np.clip(a,0,255)
        if self.t==0: A=ag(x,1,None)-x; g=kirp(x+A); B=ag(g,2,None)-g; self.S=[A,B]; self.yas=np.full((h,w),OLGUN,np.float32); o=x+A+B
        else:
            s=self.t%2; ec=self.x+self.S[0] if s==0 else self.x+self.S[0]+ort9(olgun(self.yas+1))[...,None]*self.S[1]
            (A,B),T,Tv,isik,icte=hazirla(x,self.x,mv,self.mv,self.S,ayri=True); yy,xx=np.mgrid[:h,:w].astype(np.float32); mx,my=xx+mv[...,0],yy+mv[...,1]
            y=np.minimum(cv2.remap(self.yas,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)+1,OLGUN); y=np.where(icte,y,0)*(1-np.maximum(_s(.35,.65,1-Tv),_s(.04,.08,isik))); y=np.where((mx<-.5)|(mx>w-.5)|(my<-.5)|(my>h-.5),0,y).astype(np.float32); m=ort9(olgun(y))[...,None]
            g=kirp(x+m*A) if s else x; f=ag(g,s+1,kirp(ec))-g; ayni,diger=(A,B) if s==0 else (B,A)
            n=lambda a:np.sqrt((a*a).sum(-1))/255; d=n(ayni-f); sap=_s(.012,.075,d)*_s(.3,1.1,d/(.006+np.maximum(n(ayni),n(f)))); on=np.maximum(1-T,.65*sap)[...,None]; v=diger+on*ayrinti(f-ayni,self.renk)
            if self.tahmin=="H": Bt=self.kazanc(x,f)*f
            else:
                Bt=B+ayrinti(f-A,self.renk)
                if self.tahmin=="G": Bk=self.kazanc(x,f)*f; p=.35*np.abs(Bk)+1.5; Bt=np.clip(Bt,Bk-p,Bk+p)
            An,Bn=(f,m*v+(1-m)*Bt) if s==0 else (m*v+(1-m)*f,m*f+(1-m)*Bt); genc=m<1; o=np.where(genc,x+An+Bn,x+f+v)
            self.S=[np.where(genc,An,f if s==0 else A).astype(np.float32),np.where(genc,Bn,B if s==0 else f).astype(np.float32)]; self.yas=y
        self.x,self.mv,self.t=x,mv,self.t+1; return kirp(o)
def kazanc57(gain):
    """gain: ChatGPT'nin large/gain.json içeriği"""
    w,b,v,c=[np.array(gain[k],np.float32) for k in("w","b","v","c")]
    def f(x,a):
        s=x/255; p=np.clip(s+a/255,0,1); d=p-s; q=np.stack([p.mean(-1)-.5,p.max(-1)-p.min(-1),d.mean(-1)*16,np.abs(d).max(-1)*16,(d.max(-1)-d.min(-1))*16],-1); return np.clip(np.maximum(q@w+b,0)@v+c,.45,1.1)
    return f
