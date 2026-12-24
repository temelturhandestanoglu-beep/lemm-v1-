"""son_olc.py KUME(jr|kr) : son sinavin tek puanlamasi (SON-SINAV.md, sinir 3 ve 5-10). V1 23 Aralik aksami, V2 ve V3 24 Aralik; E Ekstrapolasyon, O Ortak Hizli, G2 Gercek 2."""
import os,sys,json,numpy as np,cv2,warnings
KM=sys.argv[1]; C='/dev/shm/c9/'; os.environ['KUME']=KM; sys.argv=['x']; exec(open('/home/claude/renk/leke.py').read().split('def is_(x)')[0].split('"""',2)[2].replace("f'cik/{KM}-G2.raw'","f'/dev/shm/c9/{KM}-G2.raw'"))
sys.path.insert(0,'/home/claude/sade/cizgi'); from hat import profil; import olcgen as og
YOL_={'G2:2':C+f'{KM}-G2.raw',**{f'E:{g}':C+f'{KM}-E{g}.raw' for g in '23'},**{f'O:{g}':C+f'{KM}-O-O{g}.raw' for g in '23'},**{f'{v}:{g}':C+f'{KM}-{v}-S{g}.raw' for v in('V1','V2','V3') for g in '23'}}
AD=[a[2:] for a in j['ad']]; yy,xx=np.mgrid[:H,:W].astype('f4'); k_=lambda z:np.ones((z,z),'u1'); rms=lambda z:float(np.sqrt(np.mean(np.square(z)))) if len(z) else np.nan
lab=lambda x:cv2.cvtColor(cv2.blur(x/255.,(3,3)).astype('f4'),cv2.COLOR_RGB2LAB)
def is_(x):
    a,i=x; O=np.memmap(YOL_[a],'u1','r').reshape(-1,L,H,W,3); r={q:[np.nan]*L for q in('hat','leke','bmax','dE','dL','da','db','ince','uzak','titre')}; once=None; S=og.Sinav(f'/dev/shm/{KM}.bin',{},YOL_['G2:2'])
    for t in range(1,L):
        b=m[i,t,0,:,:,:3].astype('f4'); v=O[i,t].astype('f4'); g=G2[i,t].astype('f4'); mv,ic,ek,band,hal,uz,xc,q=S.geo(i,t); e=v-g
        if once is not None and t>=3: r['titre'][t]=float(np.abs(cv2.blur(e-og.tas(once,mv),(3,3)))[ic].mean())
        once=e
        if t<2: continue
        du=cv2.dilate((K[i,t]>0).astype('u1'),k_(9))==0; du[:4]=du[-4:]=0; du[:,:4]=du[:,-4:]=0; ya=yas(i,t); s=du&(ya<99); u=du&(ya==99)
        if s.sum()<400 or u.sum()<4000: continue
        kv,kg=(v-b)@LU,(g-b)@LU; c=np.polyfit(kg[u],kv[u],1); D=kv-np.polyval(c,kg); z=bul(D,du,3)-bul(D,du,14); r['leke'][t]=float(np.percentile(np.abs(z[s]),99))
        z=np.abs(kv-cv2.medianBlur(kv,3)); r['bmax'][t]=float(z[s].max())
        d=lab(v)-lab(g); r['dE'][t]=float(np.linalg.norm(d,axis=-1)[s].mean()); r['dL'][t],r['da'][t],r['db'][t]=[float(d[...,n_][s].mean()) for n_ in range(3)]
        hp=lambda y:y-cv2.blur(y,(5,5)); ev=hp(kv); r['ince'][t],r['uzak'][t]=rms(ev[s]),rms(ev[u])
        if (q>0)[ek].sum()>=300:
            mm=ek.astype('f4'); yb=og.ince(kv,mm,8.); bi=og.ince(b@LU,mm,8.); w=ek&(cv2.dilate(q,k_(61))>0); cc=np.polyfit(bi[w],yb[w],1); r['hat'][t]=rms(profil(yb-cc[0]*bi,q>0,ek))
    return a,i,r
def fark(x):   # iki surumun ekranda ayriligi, sahne sahne
    a,b,i=x; A,B=[np.memmap(YOL_[z],'u1','r').reshape(-1,L,H,W,3)[i].astype('i2') for z in(a,b)]; d=np.abs(A-B); w=d.max(-1)
    return a,b,i,float(d.mean()),100*float((w>2).mean()),100*float((w>4).mean()),float(np.abs((A-B).reshape(-1,3).mean(0)).max()),int(d.max()),int((d>0).sum()),d.size
if __name__=='__main__':
    np.seterr(all='ignore'); warnings.simplefilter('ignore'); A=list(YOL_); T={}
    with get_context('fork').Pool(2) as p:
        for a,i,r in p.imap_unordered(is_,[(a,i) for a in A for i in range(n)],chunksize=1): T[a,i]={q:np.array(z,'f8') for q,z in r.items()}
        F=p.map(fark,[(f'{b}:{g}',f'{a}:{g}',i) for b,a in(('V1','V2'),('V2','V3')) for g in '23' for i in range(n)])
    json.dump({f'{a}|{AD[i]}':{q:[None if np.isnan(x) else round(float(x),4) for x in z] for q,z in r.items()} for (a,i),r in T.items()},open(f'/home/claude/son9/son-{KM}.json','w'))
    o1=lambda a,i,q:float(np.sqrt(np.nanmean(T[a,i][q]**2))) if q in('hat','ince','uzak') else float(np.nanmean(T[a,i][q])); ek=lambda a,i,q:float(np.nanmax(np.abs(T[a,i][q]))); om=lambda a,q,f=o1:float(np.nanmean([f(a,i,q) for i in range(n)]))
    def tablo(ad,q,f):
        print(f'== {ad}'); print(f"{'':9s}"+''.join(f'{a:>7s}' for a in A)); [print(f'{AD[i]:9s}'+''.join(f'{f(a,i,q):7.2f}' for a in A)) for i in range(n)]; print(f"{'ORTALAMA':9s}"+''.join(f'{om(a,q,f):7.2f}' for a in A))
    tablo('cizgi izi','hat',o1); tablo('cizgi izi, EN KOTU kare','hat',ek); tablo('ton lekesi, EN KOTU kare (%99)','leke',ek); tablo('tek piksel sicramasi, EN BUYUK','bmax',ek); tablo("renk uzakligi (dE, Gercek 2)",'dE',o1); tablo('NR ince ayrintisi, seritte','ince',o1); tablo('NR ince ayrintisi, uzak duvarda','uzak',o1); tablo('titreme','titre',o1)
    print("== V2'nin V1'den, V3'un V2'den ayriligi: ortalama, >2 %, >4 %, kanal kaymasi, en cok, farkli deger")
    for a,b,i,o,iki,dort,ky,mx,say,top in F: print(f'{a} {b} {AD[i]:9s} {o:.3f} {iki:.3f} {dort:.3f} {ky:.3f} {mx} {say}/{top}')
    kal=[]
    def s(ad,ok,d): print(('gecti ' if ok else 'KALDI ')+ad+'  '+d); kal.extend([] if ok else [ad])
    for g in '23':
        nn=g+',00 '; v1,E=f'V1:{g}',f'E:{g}'; q=[f for f in F if f[0]=='V2:'+g]; s(nn+'2. V3 = V2 (en cok 1 kod, milyonda 1 deger)',max(f[7] for f in q)<=1 and sum(f[8] for f in q)<=1e-6*sum(f[9] for f in q),f'{sum(f[8] for f in q)} / {sum(f[9] for f in q)} deger, en cok {max(f[7] for f in q)}')
        q=[f for f in F if f[0]=='V1:'+g]; k=[f'{AD[f[2]]} {f[3]:.2f}/{f[4]:.2f}/{f[5]:.3f}/{f[6]:.3f}' for f in q if f[3]>.4 or f[4]>.6 or f[5]>.2 or f[6]>.1]; s(nn+"3. V2, V1'e yakin (ort 0,40; >2 %0,60; >4 %0,20; kayma 0,10)",not k,str(k or f'en cok {max(f[3] for f in q):.3f} / {max(f[4] for f in q):.3f} / {max(f[5] for f in q):.3f} / {max(f[6] for f in q):.3f}'))
        for v in('V2','V3'):
            y=f'{v}:{g}'; vv=nn+v+' '
            s(vv+'5a. cizgi ort <= Gercek 2 ve <= V1 + 0,05',om(y,'hat')<=min(om('G2:2','hat'),om(v1,'hat')+.05),f"{om(y,'hat'):.3f} / {om('G2:2','hat'):.3f} / {om(v1,'hat'):.3f}  (Ekstrapolasyon {om(E,'hat'):.3f}, Ortak Hizli {om('O:'+g,'hat'):.3f})")
            k=[f"{AD[i]} {o1(y,i,'hat'):.2f}/{o1('G2:2',i,'hat'):.2f}/{o1(v1,i,'hat'):.2f}" for i in range(n) if o1(y,i,'hat')>max(1.,1.1*o1('G2:2',i,'hat'),o1(v1,i,'hat')+.05)]; s(vv+'5b. cizgi her sahnede <= max(1,00 ; 1,1 x Gercek 2 ; V1 + 0,05)',not k,str(k or 'hepsi'))
            k=[f"{AD[i]} {ek(y,i,'leke'):.2f}/{ek(v1,i,'leke'):.2f}/{ek(E,i,'leke'):.2f}" for i in range(n) if ek(y,i,'leke')>max(ek(v1,i,'leke')+.3,1.25*ek(E,i,'leke'))]; s(vv+'6. leke, en kotu kare, her sahnede <= max(V1 + 0,3 ; 1,25 x Ekstrapolasyon)',not k,str(k or 'hepsi'))
            k=[f"{AD[i]} {ek(y,i,'bmax'):.1f}/{ek(v1,i,'bmax'):.1f}/{ek(E,i,'bmax'):.1f}" for i in range(n) if ek(y,i,'bmax')>1.15*max(ek(v1,i,'bmax'),ek(E,i,'bmax'))]; s(vv+'7. tek piksel sicramasi her sahnede <= 1,15 x max(V1 ; Ekstrapolasyon)',not k,str(k or 'hepsi'))
            s(vv+'8a. renk uzakligi ort <= 1,02 x V1',om(y,'dE')<=1.02*om(v1,'dE'),f"{om(y,'dE'):.3f} / {om(v1,'dE'):.3f}  (Ekstrapolasyon {om(E,'dE'):.3f}, Ortak Hizli {om('O:'+g,'dE'):.3f})")
            k=[f"{AD[i]} {c} {o1(y,i,c):+.2f}/{o1(v1,i,c):+.2f}" for i in range(n) for c in('dL','da','db') if abs(o1(y,i,c))>abs(o1(v1,i,c))+.1]; s(vv+'8b. L, a, b kaymasi her sahnede V1 + 0,1 icinde',not k,str(k or 'hepsi'))
            k=[f"{AD[i]} {q} {o1(y,i,q):.2f}/{o1(v1,i,q):.2f}" for i in range(n) for q in('ince','uzak') if o1(y,i,q)<.95*o1(v1,i,q)]; s(vv+'9. ince ayrinti her sahnede >= 0,95 x V1',not k,str(k or 'hepsi'))
            s(vv+'10. titreme ort <= 1,02 x V1',om(y,'titre')<=1.02*om(v1,'titre'),f"{om(y,'titre'):.3f} / {om(v1,'titre'):.3f}  (Ekstrapolasyon {om(E,'titre'):.3f}, Ortak Hizli {om('O:'+g,'titre'):.3f})")
    print('KALAN SINIR:',kal or 'yok')
