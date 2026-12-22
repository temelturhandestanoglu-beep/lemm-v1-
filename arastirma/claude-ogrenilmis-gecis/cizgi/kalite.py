"""kalite.py ADLAR : t3 kayitlari (3 sahne x 20 kare, uclu ani isik). Gercek 2'ye gore: hata rms, renk dE, ince ayrinti (guc, uyum), oynama, tek/cift, ani isik kareleri"""
import numpy as np,cv2,sys,json,os
from multiprocessing import Pool
W,H,L,n=640,384,20,3; K='/home/claude/sade/kal/'; F=W*H*3; LU=np.array([.2126,.7152,.0722],'f4')
def yol(a): return K+f't-{a}.raw' if os.path.exists(K+f't-{a}.raw') else f'/dev/shm/tv-{a}.raw'
def oku(a): return np.memmap(yol(a),'u1','r')[:n*L*F].reshape(n,L,H,W,3)
def bir(a):
    cv2.setNumThreads(1); D=np.memmap(K+'t.bin','u1','r')[:n*L*4*H*W*4].reshape(n,L,4,H,W,4); V,G=oku(a),oku('G2'); yy,xx=np.mgrid[:H,:W].astype('f4'); lab=lambda x:cv2.cvtColor(cv2.blur(x/255.,(3,3)).astype('f4'),cv2.COLOR_RGB2LAB); o={k:[] for k in('rms','isik','dE','hf','uy','oyn','tc','kt')}
    for i in range(n):
        E=[]; tc=[]
        for t in range(L):
            v,g=V[i,t].astype('f4'),G[i,t].astype('f4'); e=v-g; E.append(e)
            if t<2: continue
            flas=i<3 and t in(5,6,7,8,14,15,16,17); r=float((e**2).mean()); (o['isik'] if flas else o['rms']).append(r)
            if not flas: o['kt'].append(float((cv2.blur(e,(9,9))**2).mean()))
            o['dE'].append(np.linalg.norm(lab(v)-lab(g),axis=-1).mean()); hv,hg=v-cv2.blur(v,(5,5)),g-cv2.blur(g,(5,5)); o['hf'].append((hv**2).mean()/(hg**2).mean()); o['uy'].append((hv*hg).sum()/(hg*hg).sum())
            mv=np.ascontiguousarray(D[i,t,2]).view('<f2').reshape(H,W,2).astype('f4'); p=cv2.remap(E[t-1],xx+mv[...,0],yy+mv[...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); d=cv2.blur(e-p,(3,3)); ic=(xx+mv[...,0]>=0)&(xx+mv[...,0]<W-1)&(yy+mv[...,1]>=0)&(yy+mv[...,1]<H-1)
            if t>2 and not flas: o['oyn'].append(np.abs(d)[ic].mean()); 
            tc.append((1 if t%2 else -1)*d)
        o['tc'].append(float(np.abs(np.mean(tc,0)).mean()))
    f=lambda k:np.mean(o[k]); return a,[f('rms')**.5,f('kt')**.5,f('isik')**.5,f('dE'),f('hf')**.5,f('uy'),f('oyn'),f('tc')]
if __name__=='__main__':
    ad=sys.argv[1].split(',')
    print(f"{'':10s}"+''.join(f'{x:>9s}' for x in('G2 rms','genis','isik rms','dE','ayrinti','uyum','oynama','tek/cift')))
    with Pool(1) as p:
        for a,r in p.imap(bir,ad): print(f'{a:10s}'+''.join(f'{x:9.3f}' for x in r),flush=True)
