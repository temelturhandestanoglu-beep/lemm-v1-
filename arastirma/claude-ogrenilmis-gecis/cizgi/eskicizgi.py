"""eskicizgi.py ONEK sahneler yontem:guc .. : kenar izi yalniz bir onceki degil, iki ve uc kare onceki sinirlarda da (baska sinirin 8 px yakini sayilmaz)"""
import sys,numpy as np,cv2,olcgen as o
from hat import profil,R
from multiprocessing import get_context
K='/home/claude/sade/kayit/'
def yolu(on,s,a): n,g=a.split(':'); C=f'/dev/shm/{on}{s}'; return C+'.g2' if n=='G2' else (f'{K}{on}{s}-{n}{g}.raw' if n in('E','G') else f'/dev/shm/v-{on}{s}-{n}-{g}.raw')
rms=lambda z:float(np.sqrt(np.mean(np.square(z)))) if len(z) else np.nan
kenar=lambda q:(cv2.dilate(q,o.k(17))>0)&(cv2.erode(q,o.k(17))==0)
def is_(x):
    on,s,a=x; C=f'/dev/shm/{on}{s}'; S=o.Sinav(C+'.bin',{a:yolu(on,s,a)},C+'.g2'); V=S.oku(a); Z={1:[],2:[],3:[]}; H=[]
    for t in range(1,S.L):
        mv,ic,ek,band,hal,uz,xx,q=S.geo(0,t); H=[(o.tas(z,mv,cv2.INTER_NEAREST)*ic).astype('u1') for z in H]; H=[q]+H[:2]     # H[k-1]: k kare onceki siluetin simdiki yeri
        if t<3: continue
        b=S.gir(0,t); kk=(V(0,t)-b)@o.LU; m=ek.astype('f4'); yb=o.ince(kk,m,8.); b8=o.ince(b@o.LU,m,8.); w=ek&(cv2.dilate(q,o.k(61))>0)
        if w.sum()<500: continue
        c=np.polyfit(b8[w],yb[w],1); y=yb-c[0]*b8
        for j,z in enumerate(H):
            if ((z>0)&ek).sum()<=300: continue
            g=ek.copy()
            for i,z2 in enumerate(H[:j]): g&=~kenar(z2)
            Z[j+1]+=profil(y,z>0,g)
    return s,a,S.AD[0],[rms(Z[j]) for j in(1,2,3)]
if __name__=='__main__':
    on=sys.argv[1]; sah=[int(x) for x in sys.argv[2].split(',')]; A=sys.argv[3:]
    with get_context('fork').Pool(2) as p: Z={(s,a):(n,r) for s,a,n,r in p.map(is_,[(on,s,a) for s in sah for a in A],chunksize=1)}
    print(f"{'':12s}"+''.join(f'{a:>20s}' for a in A)+'   sinir: 1 / 2 / 3 kare once')
    for s in sah: print(f'{Z[(s,A[0])][0]:12s}'+''.join('   '+'/'.join(f'{v:5.2f}' for v in Z[(s,a)][1]) for a in A))
    print(f"{'ortalama':12s}"+''.join('   '+'/'.join(f'{np.nanmean([Z[(s,a)][1][j] for s in sah]):5.2f}' for j in range(3)) for a in A))
