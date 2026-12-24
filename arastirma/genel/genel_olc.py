"""genel_olc.py KUME(vr|vs|vg) : genel sinavin olculeri (GENEL-SINAV.md 1-7), sonuc genel-KUME.json. Olcu tanimlari son sinavdaki (son_olc.py), gercek resimde bolge = kenarlar disinda butun kare.
V3 Sade V3, H Sade V3 + hale koruyucusu, E Ekstrapolasyon, O Ortak Hizli, G2 Gercek 2."""
import os,sys,json,numpy as np,cv2,warnings
KM=sys.argv[1]; C='/dev/shm/c9/'; V='/home/claude/genel/veri/'; os.environ['KUME']=KM; sys.argv=['x']; exec(open('/home/claude/renk/leke.py').read().split('def is_(x)')[0].split('"""',2)[2].replace("f'cik/{KM}-G2.raw'","f'/home/claude/genel/veri/{KM}-G2.raw'"))
sys.path.insert(0,'/home/claude/sade/cizgi'); from hat import profil; import olcgen as og
YOL_={'G2:2':V+f'{KM}-G2.raw',**{f'E:{g}':V+f'{KM}-E{g}.raw' for g in '23'},**{f'O:{g}':C+f'{KM}-O-O{g}.raw' for g in '23'},**{f'V3:{g}':C+f'{KM}-V3-S{g}.raw' for g in '23'},**{f'H:{g}':C+f'{KM}-H-S{g}.raw' for g in '23'}}
AD=[a[2:] for a in j['ad']]; CIZ=KM!='vg'; k_=lambda z:np.ones((z,z),'u1'); rms=lambda z:float(np.sqrt(np.mean(np.square(z)))) if len(z) else np.nan; hp=lambda y:y-cv2.blur(y,(5,5))
lab=lambda x:cv2.cvtColor(cv2.blur(x/255.,(3,3)).astype('f4'),cv2.COLOR_RGB2LAB); OL=('hat','leke','bmax','dE','dL','da','db','ince','uzak','titre'); gk=lambda z,w,s:cv2.GaussianBlur(np.where(w,z,0).astype('f4'),(0,0),s)/np.maximum(cv2.GaussianBlur(w.astype('f4'),(0,0),s),1e-3)
def is_(x):
    a,i=x; O=np.memmap(YOL_[a],'u1','r').reshape(-1,L,H,W,3); r={q:[np.nan]*L for q in OL}; once=None; S=og.Sinav(f'/dev/shm/{KM}.bin',{},YOL_['G2:2']); pay=np.zeros(3); kenar=np.zeros(2)
    for t in range(1,L):
        b=m[i,t,0,:,:,:3].astype('f4'); v=O[i,t].astype('f4'); g=G2[i,t].astype('f4'); mv,ic,ek,band,hal,uz,xc,q=S.geo(i,t); e=v-g
        if once is not None and t>=3: r['titre'][t]=float(np.abs(cv2.blur(e-og.tas(once,mv),(3,3)))[ic].mean())
        once=e
        if t<2: continue
        du=cv2.dilate((K[i,t]>0).astype('u1'),k_(9))==0; du[:4]=du[-4:]=0; du[:,:4]=du[:,-4:]=0; kv,kg=(v-b)@LU,(g-b)@LU; d=lab(v)-lab(g)
        if CIZ:
            ya=yas(i,t); s=du&(ya<99); u=du&(ya==99)
            k=K[i,t]>0; o=v@LU; bb=b@LU; dw=cv2.distanceTransform((~k).astype('u1'),cv2.DIST_L2,5); df=cv2.distanceTransform(k.astype('u1'),cv2.DIST_L2,5); wb=(dw>2.5)&(dw<9); fb=(df>2.5)&(df<9)
            Bg,Bo,Fg,Fo=gk(bb,wb,3.),gk(o,wb,3.),gk(bb,fb,3.),gk(o,fb,3.); y0=np.zeros((H,W),bool); y0[8:-8,8:-8]=1; w=y0&(np.abs(Bg-Fg)>30)&(dw<2.4)&(df<2.4); us=lambda z,p,q_:np.maximum(0,z-np.maximum(p,q_)); fz=np.maximum(0,us(o,Bo,Fo)-us(bb,Bg,Fg))[w]; kenar+=[(fz>6).sum(),fz.size]
            if s.sum()<400 or u.sum()<4000: continue
            c=np.polyfit(kg[u],kv[u],1); D=kv-np.polyval(c,kg); z=bul(D,du,3)-bul(D,du,14); r['leke'][t]=float(np.percentile(np.abs(z[s]),99)); ev=hp(kv); r['uzak'][t]=rms(ev[u])
            if (q>0)[ek].sum()>=300:
                mm=ek.astype('f4'); yb=og.ince(kv,mm,8.); bi=og.ince(b@LU,mm,8.); w=ek&(cv2.dilate(q,k_(61))>0); cc=np.polyfit(bi[w],yb[w],1); r['hat'][t]=rms(profil(yb-cc[0]*bi,q>0,ek))
        else: s=du; ev=hp(kv); G=hp(kg)[s].astype('f8'); y=ev[s].astype('f8'); pay+=[(y*G).sum(),(G*G).sum(),(y*y).sum()]
        z=np.abs(kv-cv2.medianBlur(kv,3)); r['bmax'][t]=float(z[s].max()); r['dE'][t]=float(np.linalg.norm(d,axis=-1)[s].mean()); r['dL'][t],r['da'][t],r['db'][t]=[float(d[...,n_][s].mean()) for n_ in range(3)]; r['ince'][t]=rms(ev[s])
    return a,i,r,(pay[0]/pay[1] if pay[1] else np.nan),[float(x) for x in kenar]
def hale(x):   # acik ile kapali: cevresinden koyu piksel, yeni benek ve silinen (sinav.py, benek.py)
    g,i=x; A,B=[np.memmap(YOL_[f'{a}:{g}'],'u1','r').reshape(-1,L,H,W,3)[i] for a in('V3','H')]; koyu=yk=y=gd=0; enk=0.; de=[]; R=lambda z:z-cv2.medianBlur(z,3)
    for t in range(1,L):
        a,b=A[t].astype('f4')@LU,B[t].astype('f4')@LU; f=cv2.erode(a,k_(5))-b; koyu+=int((f>3).sum()); enk=max(enk,float(f.max())); P,S=R(a),R(b); u,v=np.abs(P),np.abs(S); yk+=int(((v>=8)&(v>u+6)&(S<0)).sum()); y+=int(((v>=8)&(v>u+6)).sum()); gd+=int(((u>=8)&(u>v+6)).sum()); de.append(100*float((np.abs(a-b)>2).mean()))
    return g,i,dict(koyu=koyu,enkoyu=enk,yenikoyu=yk,yeni=y,giden=gd,degisen=float(np.mean(de)))
if __name__=='__main__':
    np.seterr(all='ignore'); warnings.simplefilter('ignore'); A=list(YOL_); J={'ad':AD,'r':{},'pay':{},'kenar':{},'hale':{}}
    with get_context('fork').Pool(2) as p:
        for a,i,r,py,ke in p.imap_unordered(is_,[(a,i) for a in A for i in range(n)],chunksize=1): z=f'{a}|{AD[i]}'; J['r'][z]={q:[None if np.isnan(x) else round(float(x),5) for x in w] for q,w in r.items()}; J['pay'][z]=None if np.isnan(py) else float(py); J['kenar'][z]=ke
        for g,i,h in p.map(hale,[(g,i) for g in '23' for i in range(n)]): J['hale'][f'{g}|{AD[i]}']=h
    json.dump(J,open(f'/home/claude/genel/genel-{KM}.json','w')); print(KM,'olculdu')
