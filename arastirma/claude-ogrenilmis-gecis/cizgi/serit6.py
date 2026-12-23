"""serit6.py ONEK sahneler yontem:guc .. : yeni acilan seridin cevresinden (ayni renkli, 29-41 px otesi) farki, Gercek 2'ye bakmadan. Katki, once ayni parlakliktaki halka yerlerine gore duzeltilir (dogru uydurma), 4 px yumusatilir. rms, 8 bit kod; 0 = ayirt edilmiyor"""
import sys,numpy as np,cv2,olcgen as o
from eskicizgi import yolu
from multiprocessing import get_context
def is_(x):
    on,s,a=x; C=f'/dev/shm/{on}{s}'; S=o.Sinav(C+'.bin',{a:yolu(on,s,a)},C+'.g2'); V=S.oku(a); R=[]; I=[]
    for t in range(3,S.L):
        mv,ic,ek,band,hal,uz,xx,q=S.geo(0,t)
        if band.sum()<300 or uz.sum()<300: continue
        b=S.gir(0,t); k=(V(0,t)-b)@o.LU; l=b@o.LU; c=np.polyfit(l[uz],k[uz],1) if l[uz].std()>1.5 else (0.,k[uz].mean()); r=k-(c[0]*l+c[1]); m=ek.astype('f4'); bl=cv2.GaussianBlur(r*m,(0,0),4.)/np.maximum(cv2.GaussianBlur(m,(0,0),4.),.04); R.append((bl[band]**2).mean()); I.append(bl[band].mean())
    return s,a,S.AD[0],float(np.sqrt(np.mean(R))) if R else np.nan,np.round(I,1)
if __name__=='__main__':
    on=sys.argv[1]; sah=[int(x) for x in sys.argv[2].split(',')]; A=sys.argv[3:]
    with get_context('fork').Pool(2) as p: Z={(s,a):(n,v,i) for s,a,n,v,i in p.map(is_,[(on,s,a) for s in sah for a in A],chunksize=1)}
    print(f"{'serit-cevre':14s}"+''.join(f'{a:>9s}' for a in A))
    for s in sah: print(f'{Z[(s,A[0])][0]:14s}'+''.join(f'{Z[(s,a)][1]:9.2f}' for a in A))
    for s in sah:
        for a in A: print('   ',Z[(s,a)][0],f'{a:7s}',' '.join(f'{v:+.1f}' for v in Z[(s,a)][2]))
