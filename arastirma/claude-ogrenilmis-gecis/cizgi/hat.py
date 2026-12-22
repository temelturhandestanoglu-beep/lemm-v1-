"""hat.py : gorunur cizgi olcusu. Onceki karedeki figurun tasinmis sinirinin 32x32 px'lik parcalarinda, katki (cikti-girdi) parlakliginin sinira DIK profili; parca boyunca ortalandigi icin duvar dokusu ve
rastgele ayrinti silinir, yalniz sinir boyunca tutarli olan kalir. Yumusak gecis (ikinci derece egri) cikarilir; kalan profilin tepe-dip farki = cizginin yuksekligi, 8 bit kod. taban: ayni sinirin 24 px otesi."""
import numpy as np,cv2
K=32; R=7
def profil(y,q,ek):
    """y: katki parlakligi, q: eski siluet, ek: gecerli duvar. Donus: her parca icin tepe-dip"""
    q=q.astype('u1'); sd=np.where(q>0,.5-cv2.distanceTransform(q,cv2.DIST_L2,5),cv2.distanceTransform(1-q,cv2.DIST_L2,5)-.5); m=ek&(np.abs(sd)<=R+.5); H,W=q.shape
    if m.sum()<200: return []
    ys,xs=np.nonzero(m); b=np.clip(np.floor(sd[m]+R+.5).astype(int),0,2*R); c=(ys//K)*(W//K+1)+xs//K; n=(H//K+1)*(W//K+1); ad=np.zeros((n,2*R+1)); tp=np.zeros_like(ad); np.add.at(ad,(c,b),1); np.add.at(tp,(c,b),y[m]); out=[]
    x=np.arange(-R,R+1.); X=np.stack([x*0+1,x,x*x],1)
    for i in range(n):
        ok=ad[i]>=12
        if ok[R-3:R+4].all() and ok.sum()>=10: p=tp[i][ok]/ad[i][ok]; w=np.sqrt(ad[i][ok]); cf=np.linalg.lstsq(X[ok]*w[:,None],p*w,rcond=None)[0]; r=p-X[ok]@cf; out.append(r.max()-r.min())
    return out
def olc(V,gir,geo,LU,s,ts,tas,kt,ince):
    """V(s,t) goruntu; donus (cizgi, taban, en kotu %10)"""
    A,B=[],[]
    for t in ts:
        mv,ic,ek,band,hal,uz,x=geo(s,t); q=(tas(kt[s,t-1],mv,cv2.INTER_NEAREST)>0)&ic
        if (q&ek).sum()<300: continue
        b=gir(s,t); y=(V(s,t)-b)@LU; m=ek.astype('f4'); yb=ince(y,m,8.); bi=ince(b@LU,m,8.); w=ek&(cv2.dilate(q.astype('u1'),np.ones((61,61),'u1'))>0); c=np.polyfit(bi[w],yb[w],1); yb=yb-c[0]*bi     # agin ayrintiyi guclendirmesi cizgi degil
        A+=profil(yb,q,ek); n=np.hypot(mv[...,0],mv[...,1]); v=mv[(q&ek)].mean(0); l=max(np.hypot(*v),1e-3); d=-v/l*24      # serit tarafinin otesi
        for z in (1,-1):
            q2=cv2.warpAffine(q.astype('u1'),np.float32([[1,0,z*d[0]],[0,1,z*d[1]]]),(q.shape[1],q.shape[0]),flags=cv2.INTER_NEAREST); uzak=ek&(cv2.dilate(((q)|(kt[s,t]>0)).astype('u1'),np.ones((2*R+5,2*R+5),'u1'))==0); B+=profil(yb,q2,uzak)
    f=lambda z:(float(np.sqrt(np.mean(np.square(z)))) if len(z) else float('nan')); return f(A),f(B),(float(np.percentile(A,90)) if A else float('nan')),len(A)
if __name__=='__main__':
    import sys; ad=sys.argv[1:]; sys.argv=sys.argv[:1]; import sinav2_olc as z
    for x in ad:
        if x not in z.YOL and x!='G2': z.YOL[x]=f'a-{x}'
    print(f"{'':12s}"+''.join(f'{a:>17s}' for a in ad)+'   (cizgi/taban/%90)')
    top={a:[] for a in ad}
    for i in z.IZ:
        r=''
        for a in ad: c,t,p,n=olc(z.oku(a),z.gir,z.geo,z.LU,i,range(3,z.L),z.tas,z.kt,z.ince); r+=f'  {c:4.2f}/{t:4.2f}/{p:4.2f}'; top[a].append((c,t))
        print(f'{z.AD[i]:12s}{r}  n={n}')
    print(f"{'ortalama':12s}"+''.join(f"  {np.nanmean([q[0] for q in top[a]]):4.2f}/{np.nanmean([q[1] for q in top[a]]):4.2f}     " for a in ad))
