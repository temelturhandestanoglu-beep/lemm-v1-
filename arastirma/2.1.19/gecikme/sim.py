"""Koprudeki kare zinciri: 32 bit oyun -> host -> NR -> kare uretimi. Olculen WaW degerleriyle (24 Aralik, da6fad5b/c1b6c166 kayitlari).
Butun sureler ms. Denetleyici yalniz oyun tarafinin bildigi iki sayiyi kullanir: Answer'da beklenen sure ve host'un bir onceki karede NR icin bekledigi sure."""
import random,statistics as st,sys
def yuk(n,tohum,nr=13.25,gen=2.6,g=2.5,gd=.9,sic=.004,nrs=.25):
    r=random.Random(tohum); a=[]; kay=0.
    for k in range(n):
        kay=.995*kay+r.gauss(0,.03)                       # sahneyle yavas degisen NR suresi
        G=max(.6,r.gauss(g,.25)); N=max(1,nr+kay+r.gauss(0,nrs)); E=max(.2,r.gauss(gen,.15)); D=max(.2,r.gauss(gd,.12))
        if r.random()<sic: G+=r.uniform(2,10)               # oyunun ani islemci isi
        if r.random()<sic: N+=r.uniform(2,8)
        a.append((G,N,E,D))
    return a
class Yok:
    def uyku(s,w1,w2,ara): return 0.
def kos(yk,dt,M=3,fps_sinir=0.):
    n=len(yk); R=F=Fo=0.; ret=0.; W2=0.; gdone=0.; S=[];P=[];Z=[];w1s=[];w2s=[];us=[]; kul=0.; son=0.; aralik=[]
    Rk=[0.]*(n+1); Fk=[0.]*(n+1); Dk=[0.]*(n+1)
    for k in range(1,n+1):
        G,N,E,D=yk[k-1]; w1=w1s[-1] if w1s else 0.; w2=w2s[-2] if len(w2s)>1 else 0.   # son Answer ile gelen cevap bir onceki karenindir
        s=dt.uyku(w1s,w2s,k); us.append(s); s0=ret+s; S.append(s0)
        d=s0+G; a=max(d,Rk[k-1]); w1s.append(a-d); l=max(a,d+D); p=l+.62; P.append(p); ret=p+.03
        h=p+.3; b=max(h,Fk[k-1]); w2s.append(b-h)
        # NR, onceki karenin uretimi ve oyunun cizimi ayni karti paylasir
        f=max(b+.3,Fk[k-1])+N+yk[k-2 if k>1 else 0][2]+D; Fk[k]=f; Dk[k]=f+E
        Rk[k]=max(b+.6,Dk[k-1])+.7
        T=f-Fk[k-1] if k>1 else 16.; Z.append(Dk[k]+(M-1)/M*T)
        if fps_sinir:
            t=son+1000/fps_sinir
            if Z[-1]<t: Z[-1]=t
            son=Z[-1]
    c=n//10; g=[z-s for z,s in zip(Z,S)][c:]; ar=[b-a for a,b in zip(Z[c:],Z[c+1:])]; ar2=sorted(ar)
    bek=[a+b for a,b in zip(w1s,w2s)][c:]
    return dict(gecikme=st.mean(g),g95=sorted(g)[int(.95*len(g))],fps=1000/st.mean(ar),p99=ar2[int(.99*len(ar2))],p999=ar2[int(.999*len(ar2))],enk=ar2[-1],uyku=st.mean(us[c:]),w1=st.mean(w1s[c:]),w2=st.mean(w2s[c:]),bosa=sum(x<=0.001 for x in bek)/len(bek))
class Denet:
    """son K karenin en kucuk bosluguna gore: bosluk = Answer'da beklenen + host'ta beklenen. Pay kadar birakir. Yavas artar, hemen azalir."""
    def __init__(s,pay=2.5,K=32,art=.25,tavan=30.,gir=4.): s.pay,s.K,s.art,s.tavan,s.gir=pay,K,art,tavan,gir; s.u=0.; s.dur=0
    def uyku(s,w1s,w2s,k):
        if len(w2s)<s.K+4: return 0.
        # k karesine baslarken bilinen: k-1'in w1'i, k-2'nin w2'si
        b=[w1s[i]+w2s[i] for i in range(len(w2s)-1-s.K,len(w2s)-1)]; son=b[-1]; enk=min(b)
        if son<s.pay*.4: s.u=max(0.,s.u-(s.pay-son)); s.dur=k+60
        elif enk<s.pay: s.u=max(0.,s.u-.02*(s.pay-enk)) if k>=s.dur-58 else s.u
        elif k>=s.dur: s.u=min(s.tavan,s.u+min(s.art,.1*(enk-s.pay)))
        return s.u if s.u>.3 else 0.
if __name__=='__main__':
    n=40000
    for ad,kw in (('WaW 3.00',{}),('hafif NR',dict(nr=7,gen=2,g=3)),('islemci sinirli',dict(nr=6,gen=1.5,g=14)),('oynak oyun',dict(g=4,sic=.03,nrs=.8)),('agir oyun',dict(g=6,gd=3,nr=14))):
        y=yuk(n,5,**kw)
        for d,o in (('bugun',Yok()),('pay2.5',Denet(2.5)),('pay3.5',Denet(3.5)),('pay2.5K64',Denet(2.5,64))):
            r=kos(y,o); print('%-16s %-10s'%(ad,d),' '.join('%s %.2f'%(a,b) for a,b in r.items()))
