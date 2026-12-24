"""genel_yargi.py : GENEL-SINAV.md 1-7. sinirlar, bir kez. Girdi genel-vr.json, genel-vs.json (cizilmis, 10 sahne), genel-vg.json (gercek, 8 kesit). a: V3 (koruma kapali), H (acik)"""
import json,sys,numpy as np
J={k:json.load(open(f'/home/claude/genel/genel-{k}.json')) for k in('vr','vs','vg')}; CZ=[(k,i) for k in('vr','vs') for i in J[k]['ad']]; GR=[('vg',i) for i in J['vg']['ad']]; HP=CZ+GR; kal=[]
D=lambda a,s,q:np.array([np.nan if x is None else x for x in J[s[0]]['r'][f'{a}|{s[1]}'][q]],'f8'); isim=lambda s:s[1]
o1=lambda a,s,q:float(np.sqrt(np.nanmean(D(a,s,q)**2))) if q in('hat','ince','uzak') else float(np.nanmean(D(a,s,q))); ek=lambda a,s,q:float(np.nanmax(np.abs(D(a,s,q)))); om=lambda a,q,S,f=o1:float(np.nanmean([f(a,s,q) for s in S])); pay=lambda a,s:J['vg']['pay'][f'{a}|{s[1]}']
def tablo(ad,q,S,f=o1,A=('V3:2','H:2','E:2','O:2','G2:2','V3:3','H:3','E:3','O:3')):
    print(f'== {ad}'); print(f"{'':10s}"+''.join(f'{a:>7s}' for a in A)); [print(f'{isim(s):10s}'+''.join(f'{f(a,s,q):7.2f}' for a in A)) for s in S]; print(f"{'ORTALAMA':10s}"+''.join(f'{om(a,q,S,f):7.3f}' for a in A))
def s_(ad,ok,d): print(('gecti ' if ok else 'KALDI ')+ad+'  '+str(d)); kal.extend([] if ok else [ad])
import warnings; warnings.simplefilter('ignore'); np.seterr(all='ignore')
tablo('1 cizgi izi','hat',CZ); tablo('2 ton lekesi, en kotu kare','leke',CZ,ek); tablo('3 tek piksel sicramasi, en buyuk','bmax',HP,ek); tablo('4 renk uzakligi (Gercek 2)','dE',HP); tablo('5 ince ayrinti, uzak duvar','uzak',CZ); tablo('5 ince ayrinti, butun','ince',GR); tablo('5 gercek ayrinti payi','ince',GR,lambda a,s,q:pay(a,s)); tablo('6 titreme','titre',HP)
for a,ad in(('V3','V3 '),('H','V3 + hale koruyucusu ')):
    for g in '23':
        y,E,O,G=f'{a}:{g}',f'E:{g}',f'O:{g}','G2:2'; n=ad+g+',00 '
        s_(n+'1a cizgi ort <= Gercek 2 ve <= Ekstrapolasyon',om(y,'hat',CZ)<=min(om(G,'hat',CZ),om(E,'hat',CZ)),f"{om(y,'hat',CZ):.3f} / {om(G,'hat',CZ):.3f} / {om(E,'hat',CZ):.3f} (Ortak Hizli {om(O,'hat',CZ):.3f})")
        k=[f"{isim(s)} {o1(y,s,'hat'):.2f} (G2 {o1(G,s,'hat'):.2f} E {o1(E,s,'hat'):.2f})" for s in CZ if o1(y,s,'hat')>max(1.,1.1*o1(G,s,'hat'),1.1*o1(E,s,'hat'))]; s_(n+'1b cizgi her sahnede',not k,k or 'hepsi')
        k=[f"{isim(s)} {ek(y,s,'leke'):.2f} (O {ek(O,s,'leke'):.2f})" for s in CZ if ek(y,s,'leke')>min(ek(O,s,'leke'),2.5)]; s_(n+'2 leke, en kotu kare, <= Ortak Hizli ve <= 2,5',not k,k or f"hepsi, en cok {max(ek(y,s,'leke') for s in CZ):.2f}")
        k=[f"{isim(s)} {ek(y,s,'bmax'):.1f} (G2 {ek(G,s,'bmax'):.1f} E {ek(E,s,'bmax'):.1f} O {ek(O,s,'bmax'):.1f})" for s in HP if ek(y,s,'bmax')>1.15*max(ek(z,s,'bmax') for z in(G,E,O))]; s_(n+'3 benek her sahnede <= 1,15 x max',not k,k or 'hepsi')
        s_(n+'4a renk ort <= Ortak Hizli',om(y,'dE',HP)<=om(O,'dE',HP),f"{om(y,'dE',HP):.3f} / {om(O,'dE',HP):.3f} (Ekstrapolasyon {om(E,'dE',HP):.3f})")
        k=[f"{isim(s)} {c} {o1(y,s,c):+.2f}" for s in HP for c in('dL','da','db') if abs(o1(y,s,c))>1]; s_(n+'4b L, a, b kaymasi <= 1,0',not k,k or f"hepsi, en cok {max(abs(o1(y,s,c)) for s in HP for c in('dL','da','db')):.2f}")
        k=[f"{isim(s)} {o1(y,s,'uzak')/o1(O,s,'uzak'):.3f}" for s in CZ if o1(y,s,'uzak')<.9*o1(O,s,'uzak')]; s_(n+'5a uzak duvarda ayrinti >= 0,9 x Ortak Hizli',not k,k or f"hepsi, en az {min(o1(y,s,'uzak')/o1(O,s,'uzak') for s in CZ):.3f}")
        k=[f'{isim(s)} {pay(y,s):.3f}' for s in GR if pay(y,s)<.85]; s_(n+'5b gercek resimde ayrinti payi >= 0,85',not k,k or f'hepsi, en az {min(pay(y,s) for s in GR):.3f}')
        s_(n+'6a titreme, cizilmis ort <= 1,02 x Ortak Hizli',om(y,'titre',CZ)<=1.02*om(O,'titre',CZ),f"{om(y,'titre',CZ):.3f} / {om(O,'titre',CZ):.3f} (Ekstrapolasyon {om(E,'titre',CZ):.3f})")
        k=[f"{isim(s)} {o1(y,s,'titre'):.3f} (O {o1(O,s,'titre'):.3f} E {o1(E,s,'titre'):.3f})" for s in GR if o1(y,s,'titre')>1.1*max(o1(O,s,'titre'),o1(E,s,'titre'))]; s_(n+'6b titreme, gercek resimde <= 1,1 x max',not k,k or 'hepsi')
for g in '23':
    v,h=f'V3:{g}',f'H:{g}'; k=[]
    for q,S,f,yon in(('hat',CZ,o1,1),('leke',CZ,ek,1),('bmax',HP,ek,1),('dE',HP,o1,1),('uzak',CZ,o1,-1),('titre',HP,o1,1)):
        k+=[f'{q} {isim(s)} {f(v,s,q):.3f}->{f(h,s,q):.3f}' for s in S if np.isfinite(f(v,s,q)) and yon*(f(h,s,q)-f(v,s,q))>max(.03,.02*abs(f(v,s,q)))]
    k+=[f'pay {isim(s)} {pay(v,s):.3f}->{pay(h,s):.3f}' for s in GR if pay(h,s)<.98*pay(v,s)]; s_(f'hale {g},00 7a hicbir olcu 0,03 ya da %2 den cok kotulesmez',not k,k or 'hepsi')
    A,B=[np.sum([J[s[0]]['kenar'][f'{z}|{s[1]}'] for s in CZ],0) for z in(v,h)]; s_(f'hale {g},00 7b goze carpan sinir pikseli <= 1/4',B[0]<=A[0]/4,f'{int(A[0])} -> {int(B[0])} ({100*A[0]/A[1]:.2f} % -> {100*B[0]/B[1]:.2f} %)')
    X=[J[s[0]]['hale'][f'{g}|{s[1]}'] for s in HP]; s_(f'hale {g},00 7c cevresinden koyu piksel 0',sum(x['koyu'] for x in X)==0,f"{sum(x['koyu'] for x in X)} piksel, en cok {max(x['enkoyu'] for x in X):.1f} basamak | "+' '.join(f"{isim(s)}:{x['koyu']}" for s,x in zip(HP,X) if x['koyu']))
    y,z=sum(x['yenikoyu'] for x in X),sum(x['giden'] for x in X); s_(f'hale {g},00 7d yeni koyu benek <= silinenin 1/20',y<=z/20,f"{y} yeni koyu, {sum(x['yeni'] for x in X)} yeni, {z} silinen | degisen piksel en cok %{max(x['degisen'] for x in X):.2f}")
print('KALAN SINIR:',kal or 'yok')
