"""dogru.py yontem:guc .. : dorduncu sinav sahneleri, t=5 ve 8. Dogru = ayni resim hareketsiz tutulup Gercek 2'nin 7 karede oturttugu katki (gecmisten iz tasimaz).
hata = yontemin katkisi - dogru, cevredeki oturmus yerlerin ortanca hatasi cikarilmis. KABA: 4 px yumusatilmis, rms; INCE: kalan, rms. yas: yer kac kare once acildi; 'eski' = acilmamis yerler (karsilastirma tabani)."""
import sys,numpy as np,cv2,olcgen as o
from eskicizgi import yolu
from multiprocessing import get_context
K='/home/claude/sade/kayit/'; SAH=[0,1,3,5,6,9]; T=(5,8); H,W=384,640
def dogru(s,t): i=SAH.index(s); d='a' if i<3 else 'b'; return np.memmap(f'{K}dur4-G2{d}.raw','u1','r').reshape(-1,7,H,W,3)[(i%3)*2+T.index(t),6].astype('f4')
yum=lambda x,m,sg=4.:cv2.GaussianBlur(x*m,(0,0),sg)/np.maximum(cv2.GaussianBlur(m,(0,0),sg),.04)
def yaslar(S,t1):
    yas=np.full((H,W),99,'f4')
    for t in range(1,t1+1): mv,ic,ek,band,hal,uz,xx,q=S.geo(0,t); yas=np.where(o.tas(S.kt[0,t-1],mv,cv2.INTER_NEAREST)>0,0,o.tas(yas,mv,cv2.INTER_NEAREST)+1); yas=np.where(ic,yas,99)
    return yas,mv,ic,ek,q
def is_(x):
    s,a=x; C=f'/dev/shm/f{s}'; S=o.Sinav(C+'.bin',{a:yolu('f',s,a)},C+'.g2'); V=S.oku(a); R={k:[[],[]] for k in(0,1,2,3,'eski')}
    for t in T:
        yas,mv,ic,ek,q=yaslar(S,t); e=(V(0,t)-dogru(s,t))@o.LU; m=ek.astype('f4'); al=yum(e,m); h=e-al; yakin=cv2.dilate((yas<6).astype('u1'),o.k(61))>0; ta=ek&(yas>20)&yakin; r=np.median(al[ta]) if ta.sum()>300 else np.median(al[ek&(yas>20)])
        for k in R:
            z=(yas==k)&ek if k!='eski' else ta
            if k==3: z=(yas>=3)&(yas<6)&ek
            if z.sum()>200: R[k][0].append(((al[z]-r)**2).mean()); R[k][1].append((h[z]**2).mean())
    f=lambda z:float(np.sqrt(np.mean(z))) if z else np.nan
    return s,a,S.AD[0],{k:(f(v[0]),f(v[1])) for k,v in R.items()}
if __name__=='__main__':
    A=sys.argv[1:]
    with get_context('fork').Pool(2) as p: Z={(s,a):(n,r) for s,a,n,r in p.map(is_,[(s,a) for s in SAH for a in A],chunksize=1)}
    for j,ad in enumerate(('KABA (ton)','INCE (cizgi, benek)')):
        print(f"{ad:20s}{'yas0':>7s}{'yas1':>7s}{'yas2':>7s}{'yas3-5':>7s}{'eski':>7s}   yas0 sahne: "+' '.join(Z[(s,A[0])][0] for s in SAH))
        for a in A: print(f'{a:20s}'+''.join(f"{np.nanmean([Z[(s,a)][1][k][j] for s in SAH]):7.2f}" for k in(0,1,2,3,'eski'))+'   '+' '.join(f"{Z[(s,a)][1][0][j]:6.2f}" for s in SAH))
