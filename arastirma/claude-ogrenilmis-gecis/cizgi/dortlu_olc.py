"""sinav7_olc.py KUME Y : yedinci sinavin tek puanlamasi. Y: yeni kural, I: ilk Sade, P: onceki paket (fb3ff0e1), E: Ekstrapolasyon, G2: Gercek 2 (2,00). Sinirlar ON-KAYIT-7.md'de.
Her olcu sahne sahne ve kare kare; ortalamayla birlikte EN KOTU kare de yazilir."""
import os,sys,json,numpy as np,cv2
KM,Y=sys.argv[1],sys.argv[2]; os.environ['KUME']=KM; sys.argv=['x']; exec(open('/home/claude/renk/leke.py').read().split('def is_(x)')[0].split('"""',2)[2])
sys.path.insert(0,'/home/claude/sade/cizgi'); from hat import profil; import olcgen as og
YOL_={**{f'O:{g}':f'cik/{KM}-o-S{g}.raw' for g in '23'},'G2:2':f'cik/{KM}-G2.raw',**{f'E:{g}':f'cik/{KM}-E{g}.raw' for g in '23'},**{f'I:{g}':f'cik/{KM}i-S{g}.raw' for g in '23'},**{f'P:{g}':f'cik/{KM}-S{g}.raw' for g in '23'},**{f'Y:{g}':f'cik/{KM}-{Y}-S{g}.raw' for g in '23'}}
AD=[a[2:] for a in j['ad']]; yy,xx=np.mgrid[:H,:W].astype('f4'); k_=lambda z:np.ones((z,z),'u1'); rms=lambda z:float(np.sqrt(np.mean(np.square(z)))) if len(z) else np.nan
lab=lambda x:cv2.cvtColor(cv2.blur(x/255.,(3,3)).astype('f4'),cv2.COLOR_RGB2LAB)
def yasF(i,t):   # yas(): yalniz kamera; figurun kendisi de yurur, o yuzden figur maskesinin izi alinir
    return yas(i,t)
def is_(x):
    a,i=x; O=np.memmap(YOL_[a],'u1','r').reshape(-1,L,H,W,3); r={q:[np.nan]*L for q in('hat','leke','benek','bmax','dE','dL','da','db','ince','uzak','pay','titre','doy')}; once=None; S=og.Sinav(f'/dev/shm/{KM}.bin',{},f'cik/{KM}-G2.raw')
    for t in range(1,L):
        b=m[i,t,0,:,:,:3].astype('f4'); v=O[i,t].astype('f4'); g=G2[i,t].astype('f4'); mv,ic,ek,band,hal,uz,xc,q=S.geo(i,t); e=v-g
        if once is not None and t>=3: r['titre'][t]=float(np.abs(cv2.blur(e-og.tas(once,mv),(3,3)))[ic].mean())
        once=e
        if t<2: continue
        du=cv2.dilate((K[i,t]>0).astype('u1'),k_(9))==0; du[:4]=du[-4:]=0; du[:,:4]=du[:,-4:]=0; ya=yasF(i,t); s=du&(ya<99); u=du&(ya==99)
        if s.sum()<400 or u.sum()<4000: continue
        kv,kg=(v-b)@LU,(g-b)@LU; c=np.polyfit(kg[u],kv[u],1); D=kv-np.polyval(c,kg); z=bul(D,du,3)-bul(D,du,14); r['leke'][t]=float(np.percentile(np.abs(z[s]),99))
        z=np.abs(kv-cv2.medianBlur(kv,3)); r['benek'][t]=float(np.percentile(z[s],99.9)); r['bmax'][t]=float(z[s].max())
        d=lab(v)-lab(g); r['dE'][t]=float(np.linalg.norm(d,axis=-1)[s].mean()); r['dL'][t],r['da'][t],r['db'][t]=[float(d[...,n_][s].mean()) for n_ in range(3)]; cv_,cg=[np.linalg.norm(lab(y)[...,1:],axis=-1)[s].mean() for y in(v,g)]; r['doy'][t]=float(cv_/max(cg,1e-6))
        hp=lambda y:y-cv2.blur(y,(5,5)); ev,eg=hp(kv),hp(kg); r['ince'][t],r['uzak'][t],r['pay'][t]=rms(ev[s]),rms(ev[u]),float((ev[s]*eg[s]).sum()/max((eg[s]**2).sum(),1e-6))
        if (q>0)[ek].sum()>=300:
            mm=ek.astype('f4'); yb=og.ince(kv,mm,8.); bi=og.ince(b@LU,mm,8.); w=ek&(cv2.dilate(q,k_(61))>0); cc=np.polyfit(bi[w],yb[w],1); r['hat'][t]=rms(profil(yb-cc[0]*bi,q>0,ek))
    return a,i,r
if __name__=='__main__':
    A=list(YOL_); T={}
    with get_context('fork').Pool(2) as p:
        for a,i,r in p.imap_unordered(is_,[(a,i) for a in A for i in range(n)],chunksize=1): T[a,i]={q:np.array(z,'f8') for q,z in r.items()}
    o1=lambda a,i,q:float(np.sqrt(np.nanmean(T[a,i][q]**2))) if q in('hat','ince','uzak') else float(np.nanmean(T[a,i][q])); ek=lambda a,i,q:float(np.nanmax(np.abs(T[a,i][q]))); om=lambda a,q,f=o1:float(np.nanmean([f(a,i,q) for i in range(n)]))
    def tablo(ad,q,f): 
        print(f'== {ad}'); print(f"{'':11s}"+''.join(f'{a:>8s}' for a in A))
        for i in range(n): print(f'{AD[i]:11s}'+''.join(f'{f(a,i,q):8.2f}' for a in A))
        print(f"{'ORTALAMA':11s}"+''.join(f'{om(a,q,f):8.2f}' for a in A))
    np.seterr(all='ignore'); import warnings; warnings.simplefilter('ignore')
    tablo('cizgi (kenar izi)','hat',o1); tablo('cizgi, EN KOTU kare','hat',ek); tablo('leke, EN KOTU kare (%99)','leke',ek); tablo('tek piksel sicramasi, EN BUYUK','bmax',ek); tablo('seritte renk uzakligi (dE, Gercek 2)','dE',o1); tablo('seritte NR ince ayrintisi (kod)','ince',o1); tablo('uzak duvarda NR ince ayrintisi','uzak',o1); tablo('titreme','titre',o1)
    import json as J
    q=dict(cizgi=[om(a,'hat') for a in A],cizgi_kotu=[om(a,'hat',ek) for a in A],leke_kotu=[om(a,'leke',ek) for a in A],piksel=[om(a,'bmax',ek) for a in A],dE=[om(a,'dE') for a in A],ince=[om(a,'ince') for a in A],uzak=[om(a,'uzak') for a in A],titre=[om(a,'titre') for a in A]); J.dump(dict(A=A,q=q),open(f'dortlu-{KM}.json','w'))
    print('OZET '+KM); print(f"{'':12s}"+''.join(f'{a:>8s}' for a in A))
    for k_ad,v in q.items(): print(f'{k_ad:12s}'+''.join(f'{x:8.3f}' for x in v))
