"""olcgen.py : ikinci sinavin olculeri (sinav2_olc.py, hat.py) dosya adlarindan bagimsiz. kur(BIN, {ad: ham dosya}, G2 dosyasi)."""
import json,numpy as np,cv2
from hat import profil,R
cv2.setNumThreads(1); W,H=640,384; P=W*H
LU=np.array([.2126,.7152,.0722],'f4'); k=lambda n:np.ones((n,n),'u1'); yy,xx=np.mgrid[:H,:W].astype('f4')
lab=lambda x:cv2.cvtColor(cv2.blur(x/255.,(3,3)).astype('f4'),cv2.COLOR_RGB2LAB); tas=lambda a,mv,m=cv2.INTER_LINEAR:cv2.remap(a,xx+mv[...,0],yy+mv[...,1],m,borderMode=cv2.BORDER_REPLICATE)
ince=lambda x,m,sg:x-cv2.GaussianBlur(x*m,(0,0),sg)/np.maximum(cv2.GaussianBlur(m,(0,0),sg),.04)
class Sinav:
    def __init__(s,bin_,yol,g2,meta=None):
        B=json.load(open((meta or bin_)+'.json')); s.AD,s.L,s.IZ=B['ad'],B['L'],B['iz']; s.ISIK={int(a):b for a,b in B['isik'].items()}; s.N=len(s.AD); L=s.L
        F=[bin_] if isinstance(bin_,str) else bin_; Q=[np.memmap(z,'u1','r').reshape(-1,L,P*16) for z in F]; ek=np.cumsum([0]+[len(q) for q in Q]); assert ek[-1]==s.N
        s.g=[Q[int(np.searchsorted(ek,i,'right')-1)][i-ek[int(np.searchsorted(ek,i,'right')-1)]] for i in range(s.N)]; s.kt=np.memmap((meta or bin_)+'.kat','u1','r').reshape(s.N,L,H,W); s.yol=dict(yol); s.yol['G2']=g2; s._g={}
    def gir(s,i,t): return np.frombuffer(s.g[i][t,:P*4].tobytes(),'u1').reshape(H,W,4)[...,:3].astype('f4')
    def mvv(s,i,t): return np.frombuffer(s.g[i][t,P*8:P*12].tobytes(),'<f2').reshape(H,W,2).astype('f4')
    def oku(s,a):
        y=s.yol[a]; y=[y] if isinstance(y,str) else y; Q=[np.memmap(z,'u1','r').reshape(-1,s.L,H,W,3) for z in y]; ek=np.cumsum([0]+[len(q) for q in Q]); assert ek[-1]==s.N,(a,ek)
        def f(i,t): j=int(np.searchsorted(ek,i,'right')-1); return Q[j][i-ek[j],t].astype('f4')
        return f
    def geo(s,i,t):
        mv=s.mvv(i,t); on=s.kt[i,t-1]; su=s.kt[i,t]; ic=(xx+mv[...,0]>=1)&(xx+mv[...,0]<W-2)&(yy+mv[...,1]>=1)&(yy+mv[...,1]<H-2); q=((tas(on,mv,cv2.INTER_NEAREST)>0)&ic).astype('u1'); bos=cv2.dilate((su>0).astype('u1'),k(9))==0; ek=bos&ic
        hal=((cv2.dilate(q,k(7))-cv2.erode(q,k(5)))>0)&ek; uz=((cv2.dilate(q,k(41))-cv2.dilate(q,k(29)))>0)&ek; band=(q>0)&ek; x=np.clip(ince(tas(s.gir(i,t-1)@LU,mv),q.astype('f4'),3.),-40,40); return mv,ic,ek,band,hal,uz,x,q
    def olc(s,a,sahneler=None):
        V,G=s.oku(a),s.oku('G2'); T=[]
        for i in (range(s.N) if sahneler is None else sahneler):
            o={z:[] for z in('rms','hf','L','a','b','dE','oyn','ton')}; tc=[]; E={}; Z=[[],[],[]]; C=[]
            for t in range(2,s.L):
                v,ref=V(i,t),G(i,t); b=s.gir(i,t); mv,ic,ek,band,hal,uz,x,q=s.geo(i,t); e=v-ref; E[t]=e
                if t<3: continue
                o['rms'].append((e**2).mean()); hv,hg=v-cv2.blur(v,(5,5)),ref-cv2.blur(ref,(5,5)); o['hf'].append((hv**2).mean()/max((hg**2).mean(),1e-6)); d=lab(v)-lab(ref); [o[c].append(d[...,j].mean()) for j,c in enumerate('Lab')]; o['dE'].append(np.linalg.norm(d,axis=-1).mean())
                dd=cv2.blur(e-tas(E[t-1],mv),(3,3))
                if t not in s.ISIK.get(i,()): o['oyn'].append(np.abs(dd)[ic].mean()); tc.append((1 if t%2 else -1)*dd)
                if i in s.IZ and band.sum()>300 and hal.sum()>150 and uz.sum()>150:
                    kk=(v-b)@LU; m=ek.astype('f4'); y=ince(kk,m,5.); bi=ince(b@LU,m,5.); A=np.stack([x[band],bi[band],np.ones(band.sum())],1); cf=np.linalg.lstsq(A,y[band],rcond=None)[0]; Z[0].append(abs(cf[0])*np.sqrt((x[band]**2).mean())); y2=cv2.blur(y-cf[1]*bi,(3,3)); Z[1].append((y2[hal]**2).mean()); Z[2].append((y2[uz]**2).mean())
                    ed=e@LU; bl=cv2.GaussianBlur(ed*m,(0,0),4.)/np.maximum(cv2.GaussianBlur(m,(0,0),4.),.04); o['ton'].append(((bl[band]-np.median(bl[uz]))**2).mean())
                    yb=ince(kk,m,8.); b8=ince(b@LU,m,8.); w=ek&(cv2.dilate(q,k(61))>0); c=np.polyfit(b8[w],yb[w],1); C+=profil(yb-c[0]*b8,q>0,ek)
            r={z:float(np.mean(w)) for z,w in o.items() if w}; r['rms']=r['rms']**.5; r['hf']=r['hf']**.5
            if 'ton' in r: r['ton']=r['ton']**.5
            if tc: r['tc']=float(np.abs(np.mean(tc,0)).mean())
            if Z[0]: r['baski']=float(np.mean(Z[0])); r['cizgi']=float(np.sqrt(max(np.mean(Z[1])-np.mean(Z[2]),0)))
            if C: r['hat']=float(np.sqrt(np.mean(np.square(C))))
            T.append(r)
        return T
def tablo(S,ad,olculer=('hat','cizgi','baski','ton','rms','hf','dE','oyn','tc'),surec=2,sahne=('hat','ton','oyn','tc')):
    from multiprocessing import get_context
    with get_context('fork').Pool(surec) as p: T=dict(zip(ad,p.map(S.olc,ad,chunksize=1)))
    print(f"{'':8s}"+''.join(f'{x:>8s}' for x in olculer))
    for a in ad: print(f'{a:8s}'+''.join(f"{np.mean([r[q] for r in T[a] if q in r] or [np.nan]):8.3f}" for q in olculer))
    for q in sahne:
        print(f'-- {q}: '+' '.join(ad))
        for i,n in enumerate(S.AD):
            if any(q in T[a][i] for a in ad): print(f'   {n:14s}'+''.join(f"{T[a][i].get(q,float('nan')):8.3f}" for a in ad))
    return T
