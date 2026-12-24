"""sim5.py : erteleme denetleyicisinin son hali (urundeki Latency219.h ile ayni kural), sim4 zincirinde."""
import sys; from sim4 import *
class Son(Ertele):
    """fazla = yakalama - en kisa yakalama. Hosgoru: bos zamana gore 0..3,5 ms (host'un kendi bekledigi sureden yenir)."""
    def __init__(s,pay=2.,gir=8.,art=.05,K=64,tol=3.5): super().__init__(pay,art,gir,K); s.tol=tol; s.ceza=0
    def bil(s,w1,c,x,**k):
        s.cmin=min(s.cmin,c); fazla=c-s.cmin; bos=x+w1; s.u.append(bos); s.u=s.u[-s.K:]; s.tut+=1
        if len(s.u)<s.K: return
        p5=sorted(s.u)[int(.05*s.K)]; tol=min(s.tol,max(0.,(p5-6)/2)); s.ceza=max(0.,s.ceza-.05)+(1. if fazla>tol and x>.3 else 0.)
        if s.ceza>=3.: s.tavan=max(0.,x-1.); s.v=min(s.v,s.tavan); s.ceza=0.; s.tut=0        # kart cekismesi: bu x fazla
        elif s.tut>1200: s.tavan+=.5; s.tut=0
        h=p5-s.pay if p5>=(s.gir if s.v==0. else s.gir-1.5) else 0.
        h=min(h,s.tavan); s.v=min(h,s.v+s.art) if h>s.v else max(h,s.v-.5)
if __name__=='__main__':
    n=int(sys.argv[1]) if len(sys.argv)>1 else 12000; kt=[]
    for ad,kw in SAHNE:
        y=yuk(n,5,**kw)
        for tur in 'ABC':
            b=kos(y,Bugun(),tur); r=kos(y,Son(),tur); e=kos(y,Ertele(),tur)
            print('%-15s %s gecikme %.1f -> %.1f (temkinli %.1f) | fps %.2f -> %.2f | p99 %.2f -> %.2f | p999 %.2f -> %.2f | w1 %.1f w2 %.1f yakala %.2f x %.1f'%(ad,tur,b['gecikme'],r['gecikme'],e['gecikme'],b['fps'],r['fps'],b['p99'],r['p99'],b['p999'],r['p999'],r['w1'],r['w2'],r['yakala'],r['x']))
