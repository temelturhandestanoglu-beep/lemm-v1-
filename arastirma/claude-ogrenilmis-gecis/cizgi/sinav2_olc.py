"""sinav2_olc.py : ikinci sinavin tek puanlamasi. N2,N3 yeni kural ; S2,S3 ilk paketteki Sade ; O2,O3 Ortak Hizli ; G2 Gercek 2. Sinirlar ON-KAYIT-2.md'de."""
import sys,json,numpy as np,cv2
cv2.setNumThreads(1); W,H,L,N=640,384,10,10; P=W*H; D=sys.argv[1] if len(sys.argv)>1 else '/dev/shm'
g=np.memmap(D+'/yeni2.bin','u1','r').reshape(N,L,P*16); kt=np.memmap(D+'/yeni2.bin.kat','u1','r').reshape(N,L,H,W); B=json.load(open(D+'/yeni2.bin.json')); AD=B['ad']; IZ=B['iz']; ISIK={int(a):b for a,b in B['isik'].items()}
LU=np.array([.2126,.7152,.0722],'f4'); k=lambda n:np.ones((n,n),'u1'); yy,xx=np.mgrid[:H,:W].astype('f4')
gir=lambda s,t:np.frombuffer(g[s,t,:P*4].tobytes(),'u1').reshape(H,W,4)[...,:3].astype('f4'); mvv=lambda s,t:np.frombuffer(g[s,t,P*8:P*12].tobytes(),'<f2').reshape(H,W,2).astype('f4')
YOL=dict(N2='z-S2',N3='z-S3',S2='zs-S2',S3='zs-S3',O2='zo-O2',O3='zo-O3')
def oku(a):
    if a=='G2': Q=[np.memmap(f'{D}/{z}-G2.raw','u1','r').reshape(-1,L,H,W,3) for z in('za','zb')]; return lambda s,t:(Q[0][s,t] if s<7 else Q[1][s-7,t]).astype('f4')
    A=np.memmap(f'{D}/{YOL[a]}.raw','u1','r').reshape(N,L,H,W,3); return lambda s,t:A[s,t].astype('f4')
lab=lambda x:cv2.cvtColor(cv2.blur(x/255.,(3,3)).astype('f4'),cv2.COLOR_RGB2LAB); tas=lambda a,mv,m=cv2.INTER_LINEAR:cv2.remap(a,xx+mv[...,0],yy+mv[...,1],m,borderMode=cv2.BORDER_REPLICATE)
ince=lambda x,m,sg:x-cv2.GaussianBlur(x*m,(0,0),sg)/np.maximum(cv2.GaussianBlur(m,(0,0),sg),.04)
def geo(s,t):
    mv=mvv(s,t); on=kt[s,t-1]; su=kt[s,t]; ic=(xx+mv[...,0]>=1)&(xx+mv[...,0]<W-2)&(yy+mv[...,1]>=1)&(yy+mv[...,1]<H-2); q=((tas(on,mv,cv2.INTER_NEAREST)>0)&ic).astype('u1'); bos=cv2.dilate((su>0).astype('u1'),k(9))==0; ek=bos&ic
    hal=((cv2.dilate(q,k(7))-cv2.erode(q,k(5)))>0)&ek; uz=((cv2.dilate(q,k(41))-cv2.dilate(q,k(29)))>0)&ek; band=(q>0)&ek; x=np.clip(ince(tas(gir(s,t-1)@LU,mv),q.astype('f4'),3.),-40,40); return mv,ic,ek,band,hal,uz,x
def olc(a):
    V,G=oku(a),oku('G2'); R=[]
    for s in range(N):
        o={z:[] for z in('rms','hf','L','a','b','dE','oyn')}; tc=[]; E={}; Z=[[],[],[]]
        for t in range(2,L):
            v,ref=V(s,t),G(s,t); b=gir(s,t); mv,ic,ek,band,hal,uz,x=geo(s,t); e=v-ref; E[t]=e
            if t<3: continue
            o['rms'].append((e**2).mean()); hv,hg=v-cv2.blur(v,(5,5)),ref-cv2.blur(ref,(5,5)); o['hf'].append((hv**2).mean()/max((hg**2).mean(),1e-6)); d=lab(v)-lab(ref); [o[c].append(d[...,i].mean()) for i,c in enumerate('Lab')]; o['dE'].append(np.linalg.norm(d,axis=-1).mean())
            dd=cv2.blur(e-tas(E[t-1],mv),(3,3))
            if t not in ISIK.get(s,()): o['oyn'].append(np.abs(dd)[ic].mean()); tc.append((1 if t%2 else -1)*dd)
            if s in IZ and band.sum()>300 and hal.sum()>150 and uz.sum()>150:
                kk=(v-b)@LU; y=ince(kk,ek.astype('f4'),5.); bi=ince(b@LU,ek.astype('f4'),5.); A=np.stack([x[band],bi[band],np.ones(band.sum())],1); cf=np.linalg.lstsq(A,y[band],rcond=None)[0]; Z[0].append(abs(cf[0])*np.sqrt((x[band]**2).mean())); y2=cv2.blur(y-cf[1]*bi,(3,3)); Z[1].append((y2[hal]**2).mean()); Z[2].append((y2[uz]**2).mean())
        r={z:float(np.mean(w)) for z,w in o.items() if w}; r['rms']=r['rms']**.5; r['hf']=r['hf']**.5
        if tc: r['tc']=float(np.abs(np.mean(tc,0)).mean())
        if Z[0]: r['baski']=float(np.mean(Z[0])); r['cizgi']=float(np.sqrt(max(np.mean(Z[1])-np.mean(Z[2]),0)))
        R.append(r)
    return R
if __name__=='__main__':
    from multiprocessing import Pool
    A=['N2','N3','S2','S3','O2','O3','G2']
    with Pool(2) as p: T=dict(zip(A,p.map(olc,A,chunksize=1)))
    json.dump(dict(ad=AD,olcu=T),open(D+'/yeni2-ozet.json','w'),indent=0); ort=lambda a,q:np.mean([r[q] for r in T[a] if q in r])
    print(f"{'':8s}"+''.join(f'{x:>9s}' for x in('cizgi','baski','G2 rms','ayrinti','dE','oynama','tek/cift')))
    for a,ad in zip(A,('yeni 2','yeni 3','Sade 2','Sade 3','Ortak 2','Ortak 3','Gercek2')): print(f'{ad:8s}'+''.join(f'{ort(a,q):9.3f}' for q in('cizgi','baski','rms','hf','dE','oyn','tc')))
    for n in '23':
        p_,s_=T['N'+n],T['S'+n]; g_=T['G2']; H_=[]; u=n=='2'; print(f'\n{n},00 sahne sahne (Sade -> yeni)')
        for s in range(N):
            p,q,z=p_[s],s_[s],g_[s]; f=[]
            if 'cizgi' in p and p['cizgi']-z['cizgi']>.10: f.append('cizgi')
            if u and p['rms']>1.05*q['rms']: f.append('uzaklik')
            if p['hf']<.95*q['hf']: f.append('keskinlik')
            if any(m in p and p[m]>1.10*q[m] and p[m]-q[m]>=.10 for m in('oyn','tc')): f.append('titreme')
            if any(abs(p[c]-q[c])>=.5 for c in 'Lab') or (u and any(abs(p[c])>abs(q[c])+.3 for c in 'Lab')): f.append('renk')
            c=lambda m,r=2:f"{q.get(m,float('nan')):.{r}f}->{p.get(m,float('nan')):.{r}f}"
            print(f"  {AD[s]:15s} cizgi {c('cizgi')} (G2 {z.get('cizgi',float('nan')):.2f})  baski {c('baski',3)}  rms {c('rms')}  ayrinti {c('hf',3)}  oynama {c('oyn')}  tek/cift {c('tc')}  L/a/b {p['L']-q['L']:+.2f}/{p['a']-q['a']:+.2f}/{p['b']-q['b']:+.2f}  {', '.join(f) or 'gecti'}"); H_+=[(AD[s],m) for m in f]
        N_,S_='N'+n,'S'+n; fp,fs=ort(N_,'cizgi')-ort('G2','cizgi'),ort(S_,'cizgi')-ort('G2','cizgi')
        G=[('cizgi fazlasi <= 0,03',fp<=.03),("cizgi fazlasi <= Sade'ninkinin %20'si",fp<=max(.2*fs,0) or fp<=0),('baski fazlasi <= 0,02',ort(N_,'baski')-ort('G2','baski')<=.02),('ayrinti >= 0,985',ort(N_,'hf')>=.985*ort(S_,'hf')),('oynama <= Sade',ort(N_,'oyn')<=ort(S_,'oyn')),('tek/cift <= Sade',ort(N_,'tc')<=ort(S_,'tc'))]+([('uzaklik <= %101',ort(N_,'rms')<=1.01*ort(S_,'rms'))] if u else [])
        print(f'  cizgi fazlasi: Sade {fs:.3f}, yeni {fp:.3f}'); print('  GENEL:',', '.join(f'{x}: {"gecti" if y else "KALDI"}' for x,y in G)); print('  SAHNE KALAN:',H_ or 'yok')
