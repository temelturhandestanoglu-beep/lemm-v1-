"""sim4.py : kart paylasimi dahil zincir. Oyunun cizimi ve geri okumasi, NR ve kare uretimi ayni kartta.
tur A: birlikte calisir (bekleme yok) | B: NR bolunmez, oyunun isi NR bitene dek bekler | C: NR dort parca, arada oyunun isi one gecer
Yontemler: bugun | kilit (cevap hemen toplanir) | erteleme (oyun x kadar gec baslatilir; x = bosluk - pay)"""
import sys,random,statistics as st
def yuk(n,tohum,nr=13.25,gen=2.4,g=2.5,gd=.9,sic=.004,nrs=.25,degis=None):
    r=random.Random(tohum); a=[]; kay=0.
    for k in range(n):
        kay=.995*kay+r.gauss(0,.03); g_,nr_=g,nr
        if degis: g_,nr_=degis(k,g,nr)
        G=max(.6,r.gauss(g_,.25)); N=max(1,nr_+kay+r.gauss(0,nrs)); E=max(.2,r.gauss(gen,.15)); D=max(.2,r.gauss(gd,.12))
        if r.random()<sic: G+=r.uniform(2,10)
        if r.random()<sic: N+=r.uniform(2,8)
        a.append((G,N,E,D))
    return a
class Bugun:
    kilit=False
    def x(s): return 0.
    def bil(s,**k): pass
class Hep(Bugun): kilit=True
class Ertele:
    """bos_k = x + Answer'da beklenen - (yakalama suresi - en kisa yakalama). x = son 64 karenin 5. yuzdeligi - pay; yavas artar, hemen azalir. Kart cekismesi gorulurse tavan."""
    kilit=False
    def __init__(s,pay=2.,art=.05,gir=6.,K=64): s.pay,s.art,s.gir,s.K=pay,art,gir,K; s.u=[]; s.v=0.; s.cmin=9e9; s.tavan=99.; s.tut=0
    def x(s): return s.v
    def bil(s,w1,c,x,**k):
        s.cmin=min(s.cmin,c); fazla=c-s.cmin; u=x+w1-fazla; s.u.append(u); s.u=s.u[-s.K:]; s.tut+=1
        if fazla>1.5 and x>.5: s.tavan=min(s.tavan,x)-.5; s.v=min(s.v,max(0.,s.tavan)); s.tut=0
        elif s.tut>1200: s.tavan+=.5; s.tut=0
        if len(s.u)<s.K: return
        h=sorted(s.u)[int(.05*s.K)]-s.pay
        if s.v==0. and h<s.gir-s.pay: return
        h=max(0.,min(h,s.tavan)); s.v=min(h,s.v+s.art) if h>s.v else max(h,s.v-.5)
def kos(yk,m,tur='C',M=3,uyku=lambda r:r.gauss(.15,.15)):
    r=random.Random(9); n=len(yk); ret=0.; Rp=0.; Fp=0.; kart=0.; W=[]; S=[];Z=[];w1s=[];w2s=[];cs=[];xs=[]
    isler=[]                                   # kartta sirada: (gonderildi, sure, kim) NR parcalari
    son=[]                                      # NR/uretim araliklari: (bas, bit, parca sinirlari)
    def oyun_isi(t,sure):                      # oyunun isi t'de gonderildi: ne zaman biter
        if tur=='A': return t+sure
        for a,b,sin in son[-3:]:
            if a<=t<b:
                if tur=='B': return b+sure
                return next(s for s in sin if s>=t-1e-9)+sure
        return t+sure
    for k in range(n):
        G,N,E,D=yk[k]; x=m.x(); s0=ret+(x+max(0.,uyku(r)) if x>.3 else 0.); S.append(s0)
        d=s0+G; cz=oyun_isi(s0+.6*G,D); ok=max(cz,oyun_isi(d,.3)); a=max(d,Rp); l=max(a,ok); p=l+.62; w1=a-d; c=p-a
        h=p+.1+.7; b=max(h,Fp); w2=b-h; bas=max(b+1.,kart); kb=[bas+N*(i+1)/4 for i in range(4)]; f=bas+N+(D+.3 if tur!='A' else .4*(D+.3)); son.append((bas,f,kb[:3]+[f])); Fp=f; ub=f+E; kart=ub; son.append((f,ub,[ub]))
        R=max(b+3.6,kart-N-E if False else b+3.6)+.4; T=f-(W[-1] if W else f-16.); W.append(f); Z.append(ub+(M-1)/M*T)
        m.bil(w1=w1,c=c,x=x); w1s.append(w1); w2s.append(w2); cs.append(c); xs.append(x)
        ret=R if m.kilit else p+.03; Rp=R
    c0=n//10; g=[z-s for z,s in zip(Z,S)][c0:]; ar=sorted(b-a for a,b in zip(Z[c0:],Z[c0+1:])); q=lambda v,p:sorted(v)[int(p*len(v))]
    return dict(gecikme=st.mean(g),fps=1000/st.mean(ar),p99=q(ar,.99),p999=q(ar,.999),w1=st.mean(w1s[c0:]),w2=st.mean(w2s[c0:]),w2p1=q(w2s[c0:],.01),yakala=st.mean(cs[c0:]),x=st.mean(xs[c0:]))
SAHNE=(('WaW 3.00',{}),('CoD2 2.00',dict(nr=11.5,gen=1.6,g=1.0,gd=.6)),('hafif NR',dict(nr=7,gen=2,g=3)),('islemci sinirli',dict(nr=6,gen=1.5,g=14)),('sinirda',dict(nr=9,gen=2,g=8)),('oynak oyun',dict(g=4,sic=.03,nrs=.8)),('agir cizim',dict(g=4,gd=4)),('sahne degisir',dict(degis=lambda k,g,nr:(g+(8 if (k//900)%3==1 else 0),nr-(5 if (k//900)%3==2 else 0)))))
if __name__=='__main__':
    n=int(sys.argv[1]) if len(sys.argv)>1 else 12000
    for ad,kw in SAHNE:
        y=yuk(n,5,**kw)
        for tur in 'ABC':
            for d,o in (('bugun',Bugun()),('kilit',Hep()),('ertele',Ertele())):
                r=kos(y,o,tur); print('%-15s %s %-7s'%(ad,tur,d),' '.join('%s %.2f'%(a,b) for a,b in r.items()))
