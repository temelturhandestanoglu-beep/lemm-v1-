"""neden.py : Komsu 2'nin acilan yuzeyi neden kacirdigi. Her kosul tek tek: (a) eslesen iki aday var mi, (b) kazanan 2 kod icinde mi, (c) 3x3'te 3 guvenilir, (d) kaybeden 8 kod uzakta, (e) hareket farki .75. Hareket tamsayi olsaydi ne olurdu da denenir."""
import sys; G='/home/claude/sade/komsu2/gpt/arastirma/ikinci-gecis-ogrenci/isik-ayrimi/'; sys.path[:0]=[G+'lab',G+'v2']
import numpy as np,cv2,json
from gate import address,detect; from motion import robust,_filter
cv2.setNumThreads(1); K='/home/claude/sade/kal/'; M=json.load(open(K+'t.bin.json')); W,H,L,n=640,384,M['L'],len(M['ad']); D=np.memmap(K+'t.bin','u1','r').reshape(n,L,4,H,W,4); yy,xx=np.mgrid[:H,:W].astype('f4')
for i in range(n):
    x=D[i,:,0,...,:3].astype('f4')/255; mv=np.stack([np.ascontiguousarray(D[i,t,2]).view('<f2').reshape(H,W,2).astype('f4') for t in range(L)]); dep=[np.ascontiguousarray(D[i,t,3]).view('<f4').reshape(H,W) for t in range(L)]; top=np.zeros(6); gv=[];
    for t in range(1,L):
        on=cv2.remap(dep[t-1],xx+mv[t][...,0],yy+mv[t][...,1],cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=9.); ac=(dep[t]>=.5)&(on<.5)
        m=_filter(mv[t]); y,u,ok=address(m); err=abs(x[t]-x[t-1,y,u]).max(-1); best=np.full(err.shape,np.inf,'f'); np.minimum.at(best,(y[ok],u[ok]),err[ok]); say=np.zeros(err.shape,'i'); np.add.at(say,(y[ok],u[ok]),1); iki=ok&(say[y,u]>1); b=best[y,u]; rel=ok&(err<=2/255); sup=cv2.boxFilter(rel.astype('u1'),-1,(3,3),normalize=False,borderType=cv2.BORDER_CONSTANT); w=rel&(err==b)&(sup>=3); kaz=np.zeros(err.shape,bool); kaz[y[w],u[w]]=True
        gv.append(rel[dep[t]>=.5].mean()); a=ac&ok; top+=[ac.sum(),(a&iki).sum(),(a&iki&(b<=2/255)).sum(),(a&iki&kaz[y,u]).sum(),(a&iki&kaz[y,u]&(err>b+8/255)).sum(),(a&iki&(err>b+8/255)).sum()]
    p=100*top/top[0]; print(f"{M['ad'][i]:11s} acilan {int(top[0]):6d} | iki aday %{p[1]:5.1f} | kazanan 2 kod icinde %{p[2]:5.1f} | 3 komsu destegi %{p[3]:5.1f} | 8 kod fark da var %{p[4]:5.1f} || 2 kod sarti olmasa %{p[5]:5.1f} || arka planda onceki kareyle 2 kod icinde eslesen piksel %{100*np.mean(gv):.1f}")
