"""gren.py ONEK sahneler yontem:guc .. : seritte ve uzak duvarda NR'nin ince katkisi (5x5'ten ince): oyunun kendi grenine orani (kazanc) + kalan (kod rms)"""
import sys,numpy as np,cv2,olcgen as o
from eskicizgi import yolu
from multiprocessing import get_context
def is_(x):
    on,s,a=x; C=f'/dev/shm/{on}{s}'; S=o.Sinav(C+'.bin',{a:yolu(on,s,a)},C+'.g2'); V=S.oku(a); H=[]; Z=np.zeros((2,4))
    for t in range(1,S.L):
        mv,ic,ek,band,hal,uz,xx,q=S.geo(0,t); H=[(o.tas(z,mv,cv2.INTER_NEAREST)*ic).astype('u1') for z in H]; H=[q]+H[:2]
        if t<3: continue
        w=(np.maximum.reduce(H)>0)&ek; u=ek&(cv2.dilate(np.maximum.reduce(H),o.k(15))==0)&(cv2.dilate(np.maximum.reduce(H),o.k(81))>0); v,b=V(0,t)@o.LU,S.gir(0,t)@o.LU; hp=lambda z:z-cv2.blur(z,(5,5)); e,g=hp(v-b),hp(b)
        for j,m in enumerate((w,u)): Z[j]+=((e[m]*g[m]).sum(),(g[m]**2).sum(),(e[m]**2).sum(),m.sum())
    r=[]
    for z in Z: k=z[0]/z[1]; r+= [k,(max(z[2]-k*z[0],0)/z[3])**.5,(z[1]/z[3])**.5]
    return s,a,S.AD[0],r
on=sys.argv[1]; sah=[int(x) for x in sys.argv[2].split(',')]; A=sys.argv[3:]
with get_context('fork').Pool(2) as p: Z={(s,a):(n,r) for s,a,n,r in p.map(is_,[(on,s,a) for s in sah for a in A],chunksize=1)}
for s in sah:
    print(Z[(s,A[0])][0],'oyunun greni serit/uzak %.2f/%.2f'%(Z[(s,A[0])][1][2],Z[(s,A[0])][1][5]))
    for a in A: r=Z[(s,a)][1]; print(f'    {a:7s} serit: kazanc {r[0]:+.3f} kalan {r[1]:.2f}   | uzak: kazanc {r[3]:+.3f} kalan {r[4]:.2f}')
