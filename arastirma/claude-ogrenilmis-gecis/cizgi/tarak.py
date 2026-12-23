"""tarak.py ONEK sahneler yontem:guc .. : yeni acilan yerde ince cizgi/benek hatasi: (yontem - Gercek 2) parlakliginin 5x5 ortalamadan sapmasi, rms (8 bit kod); yas 0 / 1 / 2, ve yuzde 99'u (yas 0). Ayrica ayni yerde kaba hata (5x5 ortalamanin rms'i)."""
import sys,numpy as np,cv2,olcgen as o
from eskicizgi import yolu
from multiprocessing import get_context
def is_(x):
    on,s,a=x; C=f'/dev/shm/{on}{s}'; S=o.Sinav(C+'.bin',{a:yolu(on,s,a)},C+'.g2'); V=S.oku(a); G=S.oku('G2'); yas=np.full((o.H,o.W),99,'f4'); R={0:[],1:[],2:[]}; B=[]; P=[]
    for t in range(1,S.L):
        mv,ic,ek,band,hal,uz,xx,q=S.geo(0,t); yas=np.where(o.tas(S.kt[0,t-1],mv,cv2.INTER_NEAREST)>0,0,o.tas(yas,mv,cv2.INTER_NEAREST)+1); yas=np.where(ic,yas,99)
        if t<3: continue
        e=(V(0,t)-G(0,t))@o.LU; m=ek.astype('f4'); al=cv2.blur(e*m,(5,5))/np.maximum(cv2.blur(m,(5,5)),.04); h=(e-al)
        for k in R:
            z=(yas==k)&ek
            if z.sum()>200: R[k].append((h[z]**2).mean())
        z=(yas==0)&ek
        if z.sum()>200: B.append((al[z]**2).mean()); P.append(np.percentile(np.abs(h[z]),99))
    f=lambda z:float(np.sqrt(np.mean(z))) if z else np.nan
    return s,a,S.AD[0],[f(R[0]),f(R[1]),f(R[2]),float(np.mean(P)) if P else np.nan,f(B)]
if __name__=='__main__':
    on=sys.argv[1]; sah=[int(x) for x in sys.argv[2].split(',')]; A=sys.argv[3:]
    with get_context('fork').Pool(2) as p: Z={(s,a):(n,r) for s,a,n,r in p.map(is_,[(on,s,a) for s in sah for a in A],chunksize=1)}
    print(f"{'ince hata':12s}"+''.join(f'{a:>29s}' for a in A)+'   yas 0/1/2 | %99 | kaba')
    for s in sah: r=[Z[(s,a)][1] for a in A]; print(f'{Z[(s,A[0])][0]:12s}'+''.join(f'   {v[0]:4.2f}/{v[1]:4.2f}/{v[2]:4.2f}|{v[3]:5.1f}|{v[4]:4.1f}' for v in r))
    print(f"{'ortalama':12s}"+''.join('   '+'{:4.2f}/{:4.2f}/{:4.2f}|{:5.1f}|{:4.1f}'.format(*[np.nanmean([Z[(s,a)][1][j] for s in sah]) for j in range(5)]) for a in A))
