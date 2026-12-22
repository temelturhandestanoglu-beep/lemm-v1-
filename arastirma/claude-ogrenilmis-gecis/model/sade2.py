"""Sade 2 adayı: Sade + yeni açılan yüzeyde ilk dört kare için geçişe özel düzeltme. Yalnız ekran değişir. Ağa giden görüntü, geçmiş ve saklanan katkılar Sade ile aynıdır.

    eksik = M + w(yas) * (taze - M)
    M, 1. geçiş ölçülürken:  doldurulmuş + (1 - T) * 0.7 * d * 32 / (32 + |d|)     d = taze - eski, |d| üç rengin toplam büyüklüğü (renk yönü değişmez)
    M, 2. geçiş ölçülürken:  doldurulmuş + (1 - T) * 0.6 * d                       (Sade)
    w: yüzey açıldıktan sonraki 1, 2, 3, 4. karede .25 .35 .20 .10, sonra 0

yas: güven T'nin son kez 0.5 altına düştüğü kareden beri geçen kare. Hareketle taşınır. Ekran dışından gelen yer sayılmaz.
1. geçiş ölçülürken ayrıca "önceki karede o yerde başka hareket eden bir şey vardı" koşulu aranır (önceki karenin hareket alanı, üründe bağlı).

Sayılar yalnız 15 eğitim dizisi ve üç seçim sahnesinde belirlendi, sınavdan ÖNCE sabitlendi (KURAL.md)."""
import numpy as np,cv2
from sade import hazirla,_s
W=(.25,.35,.20,.10); CA,DOY,CB=.7,32.,.6
def agirlik(yas): return np.interp(yas,(1,2,3,4,5),W+(0.,)).astype(np.float32)[...,None]
def eksik(ikinci,taze,dolu,eski,T,yas):
    """ikinci: bu karede 2. geçiş ölçüldü. T, yas: HxW"""
    d=taze-eski; y=(1-T)[...,None]; M=dolu+y*(CB*d if ikinci else CA*d*(DOY/(DOY+np.linalg.norm(d,axis=-1,keepdims=True)))); return M+agirlik(yas)*(taze-M)
class Sade2:
    def __init__(self): self.t=0; self.x=self.mv=self.y=None; self.yas=None
    def kare(self,x,mv,ag):
        x=np.asarray(x,np.float32); mv=np.asarray(mv,np.float32); h,w=x.shape[:2]
        if self.t==0: A=ag(x,1)-x; g=np.clip(x+A,0,255); B=ag(g,2)-g; self.y=[A,B]; o=x+A+B; self.yas=[np.full((h,w),99.,np.float32)]*2
        else:
            (A,B),T=hazirla(x,self.x,mv,self.mv,self.y); yy,xx=np.mgrid[:h,:w].astype(np.float32); mx,my=xx+mv[...,0],yy+mv[...,1]; ic=(mx>=-.5)&(mx<=w-.5)&(my>=-.5)&(my<=h-.5); hiz=np.hypot(mv[...,0],mv[...,1])
            onmv=self.mv if self.t>1 else mv; q=cv2.remap(onmv,mx,my,cv2.INTER_NEAREST,borderMode=cv2.BORDER_REPLICATE); P=_s(.5+.05*hiz,2+.15*hiz,np.hypot(q[...,0]-mv[...,0],q[...,1]-mv[...,1])); tas=lambda a:cv2.remap(a,mx,my,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=99)+1
            self.yas=[np.where(s*ic>.5,1,np.minimum(tas(a),99)).astype(np.float32) for s,a in zip((np.minimum(1-T,P),1-T),self.yas)]   # [1. geçiş için, 2. geçiş için]
            if self.t%2==0: f=ag(x,1)-x; o=x+f+eksik(False,f,B,A,T,self.yas[0]); self.y=[f,B]
            else: g=np.clip(x+A,0,255); f=ag(g,2)-g; o=x+f+eksik(True,f,A,B,T,self.yas[1]); self.y=[A,f]
        self.x,self.mv,self.t=x,mv,self.t+1; return np.clip(o,0,255)
