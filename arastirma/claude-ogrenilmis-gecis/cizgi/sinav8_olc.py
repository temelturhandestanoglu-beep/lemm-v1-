"""sinav8_olc.py KUME YENI SIMDI=y1 : sekizinci sinavin tek puanlamasi. Isikli sahnelerde Gercek 2'ye gore genis leke (sigma 4), olagan sahnelerde bit bit ayniliK. Sinirlar ON-KAYIT-8.md'de. Ilk isik degisiminden onceki kareler de bit bit ayni olmali.
Isigi sabit sahneler ayri kumede, sinav8_ayni.py ile bakilir (sinir 1); burada yalniz isikli sahneler."""
import os,sys,json,numpy as np,cv2
KM,YE=sys.argv[1:3]; SI=sys.argv[3] if len(sys.argv)>3 else 'y1'; sys.argv=['x',KM]; exec(open('/home/claude/leke/leke_olc.py').read().split("if __name__=='__main__':")[0])
xx,yy=np.meshgrid(np.arange(W,dtype='f4'),np.arange(H,dtype='f4')); ILK=json.load(open('/home/claude/leke/ilk8.json')); AD=j['ad']; OL=[a for a in AD if ILK[a]>=L]
Y_={**{f'{e}:{g}':f'cik/{KM}-{d}S{g}.raw' for e,d in(('S',SI+'-'),('Y',YE+'-')) for g in '23'},**{f'E:{g}':f'cik/{KM}-E{g}.raw' for g in '23'}}; QN=['duvar','renk','yesil','siluet','s_renk','s_yesil','govde','g_renk','g_yesil','ayr','titre']
def tit(x):
    a,i=x; O=np.memmap(Y_[a],'u1','r').reshape(-1,L,H,W,3); once=None; r=[np.nan]*L
    for t in range(1,L):
        e=cv2.GaussianBlur(O[i,t].astype('f4')-G[i,t].astype('f4'),(0,0),2.); mv=np.frombuffer(m[i,t,2].tobytes(),'<f2').reshape(H,W,2).astype('f4'); w=cv2.dilate((K[i,t]>0).astype('u1'),np.ones((9,9),'u1'))==0
        if once is not None and t>=2: q=cv2.remap(once,xx+mv[...,0],yy+mv[...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); w[:,:50]=w[:,-50:]=0; r[t]=float(np.abs(e-q)[w].mean())
        once=e
    return a,i,r
def tek(x): a,i=x; return is_((a,Y_[a],i)),tit(x)
if __name__=='__main__':
    T={}
    with get_context('fork').Pool(2) as p:
        for (a,i,r),(_,_,t) in p.imap_unordered(tek,[(a,i) for a in Y_ for i in range(n)]): T[a,i]=np.hstack([r,np.array(t[2:])[:,None]])
    json.dump({f'{a}|{AD[i]}':{q:[round(float(z),4) for z in r[:,k]] for k,q in enumerate(QN)} for (a,i),r in T.items()},open(f'sinav8-{KM}.json','w')); IS=[i for i in range(n) if AD[i] not in OL]
    o1=lambda a,i,q:float(np.nanmean(T[a,i][:,QN.index(q)])); ek=lambda a,i,q:float(np.nanmax(T[a,i][:,QN.index(q)])); om=lambda a,q,f=o1:float(np.mean([f(a,i,q) for i in IS]))
    for ad,q,f in(('duvar lekesi, ortalama','duvar',o1),('duvar lekesi, en kotu kare','duvar',ek),('siluet lekesi, ortalama','siluet',o1),('siluet lekesi, en kotu kare','siluet',ek),('yesil fazlaligi, en kotu kare','yesil',ek),('siluette yesil, en kotu kare','s_yesil',ek),('renk lekesi, en kotu kare','renk',ek),('govde, ortalama','govde',o1),('govde, en kotu kare','govde',ek),('ince ayrinti / Gercek 2','ayr',o1),('titreme','titre',o1)):
        print('== '+ad); print(f"{'':11s}"+''.join(f'{a:>8s}' for a in Y_)); [print(f'{AD[i]:11s}'+''.join(f'{f(a,i,q):8.2f}' for a in Y_)) for i in IS]; print(f"{'ORTALAMA':11s}"+''.join(f'{om(a,q,f):8.2f}' for a in Y_))
    kal=[]
    def s(ad,ok,d): print(('gecti ' if ok else 'KALDI ')+ad+'  '+d); kal.extend([] if ok else [ad])
    for g in '23':
        y,e,E=f'Y:{g}',f'S:{g}',f'E:{g}'; nn=g+',00 '; A,B=[np.memmap(Y_[z],'u1','r').reshape(n,L,H,W,3) for z in(e,y)]
        fk=[f'{AD[i]}: {int((A[i]!=B[i]).any(-1).sum())} piksel' for i in range(n) if AD[i] in OL and (A[i]!=B[i]).any()]; OL and s(nn+'1. isik sabitken ekran simdiki paketle bit bit ayni',not fk,str(fk or 'hepsi: '+', '.join(OL)))
        fk=[f'{AD[i]}: {int((A[i,:ILK[AD[i]]]!=B[i,:ILK[AD[i]]]).any(-1).sum())} piksel' for i in IS if (A[i,:ILK[AD[i]]]!=B[i,:ILK[AD[i]]]).any()]; s(nn+'2. ilk isik degisiminden onceki kareler bit bit ayni',not fk,str(fk or 'hepsi'))
        s(nn+'3a. yesil, en kotu kare, ort <= 0,6 x simdiki',om(y,'yesil',ek)<=.6*om(e,'yesil',ek),f"{om(y,'yesil',ek):.2f} / {om(e,'yesil',ek):.2f}  (Ekstrapolasyon {om(E,'yesil',ek):.2f})")
        k=[f"{AD[i]} {ek(y,i,q):.2f}/{ek(e,i,q):.2f}" for i in IS for q in('yesil','s_yesil') if ek(y,i,q)>max(1.15*ek(e,i,q),ek(e,i,q)+.3)]; s(nn+'3b. yesil hicbir sahnede artmiyor (%15 ya da 0,3)',not k,str(k or 'hepsi'))
        for no,q,ad,o_,pay in((4,'duvar','duvar lekesi',.85,.1),(5,'siluet','siluet lekesi',.85,.1),(6,'govde','govde',1.,.2),(7,'renk','renk lekesi',.8,.05)):
            s(nn+f'{no}a. {ad} ort <= {o_} x simdiki',om(y,q)<=o_*om(e,q),f'{om(y,q):.2f} / {om(e,q):.2f}  (Ekstrapolasyon {om(E,q):.2f})'); k=[f"{AD[i]} {f(y,i,q):.2f}/{f(e,i,q):.2f}" for f in(o1,ek) for i in IS if f(y,i,q)>1.1*f(e,i,q)+pay]; s(nn+f'{no}b. {ad} hicbir sahnede %10 + {pay} kottan fazla artmiyor (ortalama ve en kotu kare)',not k,str(k or 'hepsi'))
        s(nn+'8. titreme ort <= 1,02 x simdiki',om(y,'titre')<=1.02*om(e,'titre'),f"{om(y,'titre'):.3f} / {om(e,'titre'):.3f}  (Ekstrapolasyon {om(E,'titre'):.3f})")
        k=[f"{AD[i]} {o1(y,i,'ayr'):.2f}/{o1(e,i,'ayr'):.2f}" for i in IS if o1(y,i,'ayr')<.95*o1(e,i,'ayr')]; s(nn+'9. ince ayrinti her sahnede >= 0,95 x simdiki',not k,str(k or 'hepsi'))
    print('KALAN SINIR:',kal or 'yok')
