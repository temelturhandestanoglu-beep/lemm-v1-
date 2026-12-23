"""crhat.py AD=DOSYA ... : onceki sinavlarin cizgi olcusu (hat.py) Cronos yolundaki sahnelerde. cizgi/taban/%90, 8 bit kod"""
import sys,numpy as np,cv2
from multiprocessing import get_context
sys.path.insert(0,'/home/claude/sade/cizgi'); import olcgen as o; from hat import profil,R
import os; KM='/dev/shm/%s.bin'%os.environ.get('KUME','cr')
def is_(x):
    a,y,i=x; S=o.Sinav(KM,{a:y},y); V=S.oku(a); A,B=[],[]; su=None
    for t in range(3,S.L):
        mv,ic,ek,band,hal,uz,xx,q=S.geo(i,t); q=q>0
        if (q&ek).sum()<300: continue
        b=S.gir(i,t); y_=(V(i,t)-b)@o.LU; m=ek.astype('f4'); yb=o.ince(y_,m,8.); bi=o.ince(b@o.LU,m,8.); w=ek&(cv2.dilate(q.astype('u1'),np.ones((61,61),'u1'))>0); c=np.polyfit(bi[w],yb[w],1); yb=yb-c[0]*bi; A+=profil(yb,q,ek); v=mv[q&ek].mean(0); l=max(np.hypot(*v),1e-3); d=-v/l*24
        for z in(1,-1):
            q2=cv2.warpAffine(q.astype('u1'),np.float32([[1,0,z*d[0]],[0,1,z*d[1]]]),(q.shape[1],q.shape[0]),flags=cv2.INTER_NEAREST); uzak=ek&(cv2.dilate((q|(S.kt[i,t]>0)).astype('u1'),np.ones((2*R+5,2*R+5),'u1'))==0); B+=profil(yb,q2,uzak)
    f=lambda z:float(np.sqrt(np.mean(np.square(z)))) if len(z) else np.nan; return a,i,(f(A),f(B),float(np.percentile(A,90)) if A else np.nan,len(A))
if __name__=='__main__':
    F=[q.split('=') for q in sys.argv[1:]]; import json; AD=json.load(open(KM+'.json'))['ad']; n=len(AD); T={}
    with get_context('fork').Pool(int(__import__("os").environ.get("SUREC","2"))) as p:
        for a,i,r in p.imap_unordered(is_,[(a,y,i) for a,y in F for i in range(n)]): T[a,i]=r
    print(f"{'':10s}"+''.join(f'{x[2:]:>18s}' for x in AD)+f"{'ort (cizgi/taban)':>22s}")
    for a,_ in F: print(f'{a:10s}'+''.join('   %4.2f/%4.2f/%4.2f'%T[a,i][:3] for i in range(n))+'       %4.2f/%4.2f'%tuple(np.nanmean([T[a,i][:2] for i in range(n)],0)))
