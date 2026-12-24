"""sinav.py KUME HAM.raw SUZ.raw : SINAV.md'nin 1-6. sinirlari. KUME ks (cizilmis, figur haritasi var) ya da gs (gercek resim)."""
import json,sys,numpy as np,cv2
KM,A,B=sys.argv[1:4]; j=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L,n=j['W'],j['H'],j['L'],len(j['ad']); LU=np.float32((.2126,.7152,.0722))
m=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(n,L,4,H,W,4); A,B=[np.memmap('/dev/shm/c9/'+f,'u1','r').reshape(n,L,H,W,3) for f in (A,B)]
hp=lambda y:y-cv2.blur(y,(5,5)); ker=np.ones((5,5),'u1'); kotu=0
for i in range(n):
    q=np.zeros(3); ef=np.zeros(3); pay=[]; koyu=0; enk=0
    for t in range(1,L):
        g=m[i,t,0,:,:,:3].astype('f4')@LU; a=A[i,t].astype('f4')@LU; b=B[i,t].astype('f4')@LU; h1,h2=hp(a),hp(b); q+=[(h1**2).sum(),(h1*h2).sum(),(h2**2).sum()]; e1,e2=a-g,b-g; ef+=[(e1**2).sum(),(e1*e2).sum(),(e2**2).sum()]
        d=np.abs(b-a); pay.append(100*(d>2).mean()); alt=cv2.erode(a,ker); f=alt-b; koyu+=int((f>3).sum()); enk=max(enk,float(f.max()))
    ince=q[1]/q[0]; etki=np.sqrt(ef[2]/ef[0]); print('%-11s degisen>2 %%%.2f (en cok kare %%%.2f) | ince %.3f | NR etkisi %.3f | koyu piksel %d (en cok %.1f)'%(j['ad'][i],np.mean(pay),max(pay),ince,etki,koyu,enk))
