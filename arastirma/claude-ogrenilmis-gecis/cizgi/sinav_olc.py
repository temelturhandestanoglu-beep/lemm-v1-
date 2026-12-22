"""sinav_olc.py AD[,AD] : on gorulmemis sahne. AD -> /dev/shm/yn-<AD>.raw. Karsilastirma paketteki Sade (S2,S3), referans Gercek 2 (yna+ynb). Olculer ve esikler ON-KAYIT.md'de."""
import sys,json,numpy as np,cv2
cv2.setNumThreads(2); W,H,L,N=640,384,10,10; P=W*H; g=np.memmap('/dev/shm/yeni.bin','u1','r').reshape(N,L,P*16); kt=np.memmap('/dev/shm/yeni.bin.kat','u1','r').reshape(N,L,H,W); AD=json.load(open('/dev/shm/yeni.bin.json'))['ad']; LU=np.array([.2126,.7152,.0722],'f4'); k=lambda n:np.ones((n,n),'u1'); yy,xx=np.mgrid[:H,:W].astype('f4')
gir=lambda s,t:np.frombuffer(g[s,t,:P*4].tobytes(),'u1').reshape(H,W,4)[...,:3].astype('f4'); mvv=lambda s,t:np.frombuffer(g[s,t,P*8:P*12].tobytes(),'<f2').reshape(H,W,2).astype('f4')
def oku(a):
    if a=='G2': Q=[np.memmap(f'/dev/shm/{z}-G2.raw','u1','r').reshape(-1,L,H,W,3) for z in('yna','ync','ynb')]; return lambda s,t:(Q[0][s,t] if s<4 else Q[1][s-4,t] if s<7 else Q[2][s-7,t]).astype('f4')
    A=np.memmap(f'/dev/shm/yn-{a}.raw','u1','r').reshape(N,L,H,W,3); return lambda s,t:A[s,t].astype('f4')
lab=lambda x:cv2.cvtColor(cv2.blur(x/255.,(3,3)).astype('f4'),cv2.COLOR_RGB2LAB); tas=lambda a,mv,m=cv2.INTER_LINEAR:cv2.remap(a,xx+mv[...,0],yy+mv[...,1],m,borderMode=cv2.BORDER_REPLICATE)
ince=lambda x,m,sg:x-cv2.GaussianBlur(x*m,(0,0),sg)/np.maximum(cv2.GaussianBlur(m,(0,0),sg),.04)
IZ=[1,3,4,5,7,8,9]   # yeni yuzey acilan sahneler
def geo(s,t):
    mv=mvv(s,t); on=kt[s,t-1]; su=kt[s,t]; ic=(xx+mv[...,0]>=1)&(xx+mv[...,0]<W-2)&(yy+mv[...,1]>=1)&(yy+mv[...,1]<H-2); q=((tas(on,mv,cv2.INTER_NEAREST)>0)&ic).astype('u1'); bos=cv2.dilate((su>0).astype('u1'),k(9))==0; ek=bos&ic
    hal=((cv2.dilate(q,k(7))-cv2.erode(q,k(5)))>0)&ek; uz=((cv2.dilate(q,k(41))-cv2.dilate(q,k(29)))>0)&ek; band=(q>0)&ek; x=np.clip(ince(tas(gir(s,t-1)@LU,mv),q.astype('f4'),3.),-40,40); return mv,ic,ek,band,hal,uz,x
def olc(a):
    V,G=oku(a),oku('G2'); R=[]
    for s in range(N):
        o={z:[] for z in('rms','hf','L','a','b','dE','oyn')}; tc=[]; E={}; IZL=[[],[],[]]
        for t in range(2,L):
            v,ref=V(s,t),G(s,t); b=gir(s,t); mv,ic,ek,band,hal,uz,x=geo(s,t); e=v-ref; E[t]=e
            if t>=3:
                o['rms'].append((e**2).mean()); hv,hg=v-cv2.blur(v,(5,5)),ref-cv2.blur(ref,(5,5)); o['hf'].append((hv**2).mean()/(hg**2).mean()); d=lab(v)-lab(ref); [o[c].append(d[...,i].mean()) for i,c in enumerate('Lab')]; o['dE'].append(np.linalg.norm(d,axis=-1).mean())
                dd=cv2.blur(e-tas(E[t-1],mv),(3,3)); 
                if not(s==7 and t in(4,5,6,8,9)): o['oyn'].append(np.abs(dd)[ic].mean()); tc.append((1 if t%2 else -1)*dd)
                if s in IZ and band.sum()>300 and hal.sum()>150:
                    kk=(v-b)@LU; y=ince(kk,ek.astype('f4'),5.); bi=ince(b@LU,ek.astype('f4'),5.); A=np.stack([x[band],bi[band],np.ones(band.sum())],1); cf=np.linalg.lstsq(A,y[band],rcond=None)[0]; IZL[0].append(abs(cf[0])*np.sqrt((x[band]**2).mean())); yy_=cv2.blur(y-cf[1]*bi,(3,3)); IZL[1].append((yy_[hal]**2).mean()); IZL[2].append((yy_[uz]**2).mean())
        r={z:float(np.mean(w)) for z,w in o.items()}; r['rms']=r['rms']**.5; r['hf']=r['hf']**.5; r['tc']=float(np.abs(np.mean(tc,0)).mean())
        if IZL[0]: r['baski']=float(np.mean(IZL[0])); r['hal']=float(np.sqrt(np.mean(IZL[1]))); r['uz']=float(np.sqrt(np.mean(IZL[2]))); r['cizgi']=float(np.sqrt(max(np.mean(IZL[1])-np.mean(IZL[2]),0)))
        R.append(r)
    return R
if __name__=='__main__':
    T={a:olc(a) for a in ['S2','S3','O2','O3','G2']+sys.argv[1].split(',')}; json.dump(dict(ad=AD,olcu=T),open('/dev/shm/yeni-ozet.json','w'),indent=0)
    ort=lambda a,q,S=range(N):np.mean([T[a][s][q] for s in S if q in T[a][s]])
    print(f"{'':8s}"+''.join(f'{x:>9s}' for x in('cizgi','baski','G2 rms','ayrinti','dE','oynama','tek/cift')))
    for a in T: print(f'{a:8s}{ort(a,"cizgi",IZ):9.3f}{ort(a,"baski",IZ):9.3f}{ort(a,"rms"):9.3f}{ort(a,"hf"):9.3f}{ort(a,"dE"):9.3f}{ort(a,"oyn"):9.3f}{ort(a,"tc"):9.3f}')
    for a in sys.argv[1].split(','):
        S='S'+a[-1]; h=[]; print(f'\n{a} / {S} sahne sahne'); u=a[-1]=='2'
        for s in range(N):
            p,q=T[a][s],T[S][s]; f=[]
            if 'cizgi' in p and p['cizgi']>q['cizgi']+.10: f.append('cizgi')
            if u and p['rms']>q['rms']*1.05 and p['rms']>q['rms']+.05: f.append('uzaklik')
            if p['hf']<.95*q['hf']: f.append('keskinlik')
            if any(p[z]>q[z]*1.10 and p[z]-q[z]>=.10 for z in('oyn','tc')): f.append('titreme')
            if any(abs(p[z]-q[z])>=.5 for z in 'Lab') or (u and any(abs(p[z])>abs(q[z])+.3 for z in 'Lab')): f.append('renk')
            if s==0 and (p['rms']>q['rms']+.05 or p['tc']>q['tc']+.05): f.append('hareketsiz')
            print(f"  {AD[s]:13s} cizgi {q.get('cizgi',0):.2f}->{p.get('cizgi',0):.2f}  baski {q.get('baski',0):.3f}->{p.get('baski',0):.3f}  rms {q['rms']:.2f}->{p['rms']:.2f}  ayrinti {q['hf']:.3f}->{p['hf']:.3f}  oynama {q['oyn']:.2f}->{p['oyn']:.2f}  tek/cift {q['tc']:.2f}->{p['tc']:.2f}  L/a/b {p['L']-q['L']:+.2f}/{p['a']-q['a']:+.2f}/{p['b']-q['b']:+.2f}  {', '.join(f) or 'gecti'}"); h+=[(AD[s],z) for z in f]
        G=[('cizgi ort <= %50',ort(a,'cizgi',IZ)<=.5*ort(S,'cizgi',IZ)),('baski ort <= %60',ort(a,'baski',IZ)<=.6*ort(S,'baski',IZ)),('ayrinti ort >= .985',ort(a,'hf')>=.985*ort(S,'hf')),('oynama ort <= Sade',ort(a,'oyn')<=ort(S,'oyn')),('tek/cift ort <= Sade',ort(a,'tc')<=ort(S,'tc'))]+([('uzaklik ort <= 1.01',ort(a,'rms')<=1.01*ort(S,'rms'))] if u else [])
        print('  GENEL:',', '.join(f'{x} {"gecti" if y else "KALDI"}' for x,y in G),'| SAHNE KALAN:',h or 'yok')
