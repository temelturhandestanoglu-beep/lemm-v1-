"""Cevaba kilitli bekleme: oyun, kareyi verdikten sonra host'un cevabini (R) hemen toplar, sonra x kadar daha bekler ve oyle yeni kareye baslar.
R, onceki karenin NR'si bitince geldigi icin faz kendiliginden kilitli; x yalniz kalan boslugu alir."""
import sys,random; from sim import yuk; import statistics as st
class P0:
    ad='bugun'
    def bas(s): return False,0.
    def bil(s,w1,w2,x,kip): pass
class Kilit:
    def __init__(s,pay=2.5,K=64,q=.05,gir=5.,x_art=.1,xsiz=False): s.pay,s.K,s.q,s.gir,s.x_art,s.xsiz=pay,K,q,gir,x_art,xsiz; s.kip=False; s.x=0.; s.b=[]; s.u=[]; s.gec=0; s.dur=0
    def bas(s): return s.kip,(s.x if s.kip else 0.)
    def bil(s,w1,w2,x,kip):
        # w1: Answer'da beklenen, w2: host'ta NR icin beklenen, x: o karede uygulanan ek uyku, kip: o kare kilitli miydi
        s.n=getattr(s,'n',0)+1
        if not s.kip:
            if kip: return
            s.b.append(w1+w2); s.b=s.b[-s.K:]
            if len(s.b)==s.K and s.n>=s.dur and sorted(s.b)[int(s.q*s.K)]>s.gir: s.kip=True; s.x=0.; s.u=[]; s.gec=0
            return
        if not kip: return
        s.u.append(x+w2 if w2>.05 else x-1.); s.u=s.u[-s.K:]
        s.gec=(s.gec+1) if w2<.3 else max(0,s.gec-.05)
        if s.gec>=4:                                  # ust uste gec: once ek uyku sifir, sonra kilit birak
            if s.x>0: s.x=0.; s.gec=0; s.u=[]
            else: s.kip=False; s.b=[]; s.dur=s.n+300
            return
        if s.xsiz or len(s.u)<24: return
        v=sorted(s.u); h=max(0.,v[int(s.q*len(v))]-s.pay)
        s.x=min(h,s.x+s.x_art) if h>s.x else max(h,s.x-.5)
def kos(yk,dt,M=3,present=.6,kopya=.7):
    n=len(yk); ret=0.; S=[];Z=[];w1s=[];w2s=[];us=[];kp=[]
    Rk=[0.]*(n+1); Fk=[0.]*(n+1); Dk=[0.]*(n+1); son=(0.,0.,False)
    for k in range(1,n+1):
        G,N,E,D=yk[k-1]; S.append(ret); d=ret+G; a=max(d,Rk[k-1]); w1=a-d; w1s.append(w1)
        if k>1: dt.bil(w1s[k-2],w2s[k-2],son[0],son[2])      # bir onceki karenin cevabi simdi (ya da daha once) toplandi
        l=max(a,d+D); p=l+.62; h=p+.3; b=max(h,Fk[k-1]); w2s.append(b-h)
        f=max(b+.3,Fk[k-1])+N+yk[k-2 if k>1 else 0][2]+D; Fk[k]=f; Dk[k]=f+E; Rk[k]=max(b+present,Dk[k-1])+kopya
        kip,x=dt.bas(); ret=max(p+.03,Rk[k])+x if kip else p+.03; son=(x,0.,kip) if False else son
        son=onceki if (onceki:=getattr(dt,'_s',(0.,0.,False))) else son; dt._s=(x,0.,kip); us.append(ret-p-.03); kp.append(kip)
        T=f-Fk[k-1] if k>1 else 16.; Z.append(Dk[k]+(M-1)/M*T)
    c=n//10; g=[z-s for z,s in zip(Z,S)][c:]; ar=[b-a for a,b in zip(Z[c:],Z[c+1:])]; ar2=sorted(ar)
    return dict(gecikme=st.mean(g),g95=sorted(g)[int(.95*len(g))],fps=1000/st.mean(ar),p99=ar2[int(.99*len(ar2))],p999=ar2[int(.999*len(ar2))],enk=ar2[-1],oyun_bekler=st.mean(us[c:]),w1=st.mean(w1s[c:]),w2=st.mean(w2s[c:]),kip=sum(kp[c:])/len(kp[c:]))
SAHNE=(('WaW 3.00',{}),('hafif NR',dict(nr=7,gen=2,g=3)),('islemci sinirli',dict(nr=6,gen=1.5,g=14)),('sinirda',dict(nr=9,gen=2,g=8)),('oynak oyun',dict(g=4,sic=.03,nrs=.8)),('agir oyun',dict(g=6,gd=3,nr=14)),('CoD2 2.00',dict(nr=13,gen=2.6,g=1.5,gd=.6)))
if __name__=='__main__':
    n=int(sys.argv[1]) if len(sys.argv)>1 else 20000
    for ad,kw in SAHNE:
        y=yuk(n,5,**kw)
        for d,o in (('bugun',P0()),('kilit',Kilit(xsiz=True)),('kilit+x2.5',Kilit(2.5)),('kilit+x4',Kilit(4.))):
            r=kos(y,o); print('%-16s %-10s'%(ad,d),' '.join('%s %.2f'%(a,b) for a,b in r.items()))
