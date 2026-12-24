"""sim6.py : gec kalan karede (bekleme 0,3 ms alti) x hemen kisilir: oran karsilastirmasi. Ani sahne degisimi de var."""
import sys; from sim4 import *; from sim5 import Son
class Hizli(Son):
    def __init__(s,oran,**k): super().__init__(**k); s.oran=oran
    def bil(s,w1,c,x,**k):
        super().bil(w1=w1,c=c,x=x)
        if w1<.3 and x>.3: s.v=min(s.v,x*s.oran)
S2=SAHNE[:2]+SAHNE[5:]+(('dalgali',dict(degis=lambda k,g,nr:(g+(9 if (k//40)%6==1 else 0),nr))),)
n=int(sys.argv[1]) if len(sys.argv)>1 else 9000
for ad,kw in S2:
    y=yuk(n,5,**kw)
    for tur in 'AC':
        b=kos(y,Bugun(),tur); s='%-14s %s bugun %.1f/%.2f/%.2f/%.2f'%(ad,tur,b['gecikme'],b['fps'],b['p99'],b['p999'])
        for o in (1.,.75,.5): r=kos(y,Hizli(o),tur); s+=' | %.2f: %.1f/%.2f/%.2f/%.2f x %.1f w2p1 %.1f'%(o,r['gecikme'],r['fps'],r['p99'],r['p999'],r['x'],r['w2p1'])
        print(s)
