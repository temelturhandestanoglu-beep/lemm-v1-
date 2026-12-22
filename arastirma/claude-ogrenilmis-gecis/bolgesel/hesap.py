"""bolgesel4.py : shader'da yapilacak hali. Artik (r) agdan ONCE, tasinmis A ve B'den hesaplanir (ek tarama yok, piramide bir karo). Kume denetimi 3 piksel arayla 9 ornek."""
import numpy as np,cv2,sys
import bolgesel as b_; from bolgesel import *; import bolgesel3 as b3; from dolgu import dolgu_urun
def kume9(m):
    h,w=m.shape; yy,xx=np.mgrid[:h,:w]; return sum(m[np.clip(yy+3*j,0,h-1),np.clip(xx+3*i,0,w-1)] for j in(-1,0,1) for i in(-1,0,1))/9
def uret(X,mv,ta,Yg,varyant):
    O,TT=ozn(X,mv,ta); YT=yaslar(X,mv,TT,'T'); out={n:[None]*len(X) for n in varyant}
    for t in range(3,len(X)):
        q=O[t]; x,F,T=q['x'],q['F'],q['T']; cift=t%2==0; sade=q['Mf']+(1-T)[...,None]*.6*(F-q['Ms']); A=F if cift else q['Mf']; B0=sade if cift else F; A0=F if cift else sade; mA,mB=(q['ms'],q['mf']) if cift else (q['mf'],q['ms']); gA=G(x,A)*A; dol={}
        for n,v in varyant.items():
            if v is None: out[n][t]=np.clip(x+F+sade,0,255); continue
            N,yum,kal,e0,e1,nere=v; yas=YT[t]; g=np.clip((N+yum-yas)/yum,0,1).astype(f32); c=kume9((yas<N+yum).astype(f32)); w=g*np.clip((c-e0)/(e1-e0),0,1)
            if not cift: w=w*np.clip(yas-1,0,1)
            w=w[...,None]; P=gA
            if kal:
                if (N,nere) not in dol: Wr=(np.clip((yas-N-2)/2,0,1)*np.clip(2*T-1,0,1)).astype(f32); r=(mB-G(x,mA)*mA) if nere=='once' else (B0-gA); dol[N,nere]=dolgu_urun(r.astype(f32),Wr)
                P=gA+kal*dol[N,nere]
            out[n][t]=np.clip(x+A0+w*(A-A0)+B0+w*(P-B0),0,255)
    return out
b_.uret=uret; b3.uret=uret
if __name__=='__main__':
    VR={'Sade':None,'N7 once':(7,2,.5,.4,.6,'once'),'N7 sonra':(7,2,.5,.4,.6,'sonra'),'N7 once kal.7':(7,2,.7,.4,.6,'once'),'N7 once siki':(7,2,.5,.55,.8,'once'),'N5 once':(5,2,.5,.4,.6,'once')}
    b3.yan(VR); sys.stdout.flush(); yaz(*olc(VR))
