"""oz.py ONEK sahneler yontem:guc .. : yontemin KENDI oynamasi (Gercek 2'ye gore degil): duvarda ayni yerin katkisi bir kareden otekine ne kadar degisiyor, 3x3, ort. mutlak, 8 bit kod.  serit: 1-6 kare once acilmis yerler | duvar: butun duvar"""
import sys,numpy as np,cv2,olcgen as o
from eskicizgi import yolu
from multiprocessing import get_context
def is_(x):
    on,s,a=x; C=f'/dev/shm/{on}{s}'; S=o.Sinav(C+'.bin',{a:yolu(on,s,a)},C+'.g2'); V=S.oku(a); yas=np.full((o.H,o.W),99,'f4'); A,B=[],[]; on_=None
    for t in range(1,S.L):
        mv,ic,ek,band,hal,uz,xx,q=S.geo(0,t); yas=np.where(o.tas(S.kt[0,t-1],mv,cv2.INTER_NEAREST)>0,0,o.tas(yas,mv,cv2.INTER_NEAREST)+1); yas=np.where(ic,yas,99)
        k=(V(0,t)-S.gir(0,t))@o.LU
        if on_ is not None and t>=3 and t not in S.ISIK.get(0,()):
            d=np.abs(cv2.blur(k-o.tas(on_,mv),(3,3))); z=(yas>=1)&(yas<=6)&ek; w=(yas>=1)&ek
            if z.sum()>300: A.append(d[z].mean())
            B.append(d[w].mean())
        on_=k
    return s,a,S.AD[0],float(np.mean(A)) if A else np.nan,float(np.mean(B)) if B else np.nan
if __name__=='__main__':
    on=sys.argv[1]; sah=[int(x) for x in sys.argv[2].split(',')]; A=sys.argv[3:]
    with get_context('fork').Pool(2) as p: Z={(s,a):(n,u,v) for s,a,n,u,v in p.map(is_,[(on,s,a) for s in sah for a in A],chunksize=1)}
    print(f"{'kendi oynamasi':14s}"+''.join(f'{a:>15s}' for a in A)+'   serit/duvar')
    for s in sah: print(f'{Z[(s,A[0])][0]:14s}'+''.join(f'{Z[(s,a)][1]:9.3f}/{Z[(s,a)][2]:5.3f}' for a in A))
    print(f"{'ortalama':14s}"+''.join(f"{np.nanmean([Z[(s,a)][1] for s in sah]):9.3f}/{np.nanmean([Z[(s,a)][2] for s in sah]):5.3f}" for a in A))
