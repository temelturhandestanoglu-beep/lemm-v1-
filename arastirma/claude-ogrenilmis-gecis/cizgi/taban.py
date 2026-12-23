"""taban.py ONEK sahneler yontem:guc .. : kenar izi, ayni sinirin 24 px iki yanindaki deger (doku tabani) ve aradaki fark. fark = isaret(h2-t2)*sqrt|h2-t2|"""
import sys,numpy as np,cv2,olcgen as o
from hat import profil,R
from multiprocessing import get_context
on=sys.argv[1]; sah=[int(x) for x in sys.argv[2].split(',')]; A=sys.argv[3:]; K='/home/claude/sade/kayit/'
def yolu(s,a): n,g=a.split(':'); C=f'/dev/shm/{on}{s}'; return C+'.g2' if n=='G2' else (f'{K}{on}{s}-{n}{g}.raw' if n in('E','G') else f'/dev/shm/v-{on}{s}-{n}-{g}.raw')
rms=lambda z:float(np.sqrt(np.mean(np.square(z)))) if len(z) else np.nan
def is_(x):
    s,a=x; C=f'/dev/shm/{on}{s}'; S=o.Sinav(C+'.bin',{a:yolu(s,a)},C+'.g2'); V=S.oku(a); h,tb=[],[]
    for t in range(3,10):
        mv,ic,ek,band,hal,uz,xx,q=S.geo(0,t)
        if band.sum()<=300: continue
        b=S.gir(0,t); kk=(V(0,t)-b)@o.LU; m=ek.astype('f4'); yb=o.ince(kk,m,8.); b8=o.ince(b@o.LU,m,8.); w=ek&(cv2.dilate(q,o.k(61))>0); c=np.polyfit(b8[w],yb[w],1); y=yb-c[0]*b8; h+=profil(y,q>0,ek)
        v=mv[band].mean(0); l=max(np.hypot(*v),1e-3); d=-v/l*24
        if l<.5: continue
        yas=(cv2.dilate(((q>0)|(S.kt[0,t]>0)).astype('u1'),o.k(2*R+5))==0)
        for z in(1,-1): q2=cv2.warpAffine(q,np.float32([[1,0,z*d[0]],[0,1,z*d[1]]]),(o.W,o.H),flags=cv2.INTER_NEAREST); tb+=profil(y,q2>0,ek&yas)
    return s,a,S.AD[0],rms(h),rms(tb)
if __name__=='__main__':
    with get_context('fork').Pool(2) as p: Z={(s,a):(n,h,t) for s,a,n,h,t in p.map(is_,[(s,a) for s in sah for a in A],chunksize=1)}
    f=lambda h,t:np.sign(h*h-t*t)*np.sqrt(abs(h*h-t*t)); print(f"{'':12s}"+''.join(f'{a:>20s}' for a in A)+'    iz / taban / fark')
    for s in sah: print(f'{Z[(s,A[0])][0]:12s}'+''.join(f"   {Z[(s,a)][1]:5.2f}/{Z[(s,a)][2]:4.2f}/{f(*Z[(s,a)][1:]):5.2f}" for a in A))
    print(f"{'ortalama':12s}"+''.join(f"   {np.nanmean([Z[(s,a)][1] for s in sah]):5.2f}/{np.nanmean([Z[(s,a)][2] for s in sah]):4.2f}/{np.nanmean([f(*Z[(s,a)][1:]) for s in sah]):5.2f}" for a in A))
