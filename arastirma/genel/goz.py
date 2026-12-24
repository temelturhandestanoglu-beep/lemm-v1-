"""goz.py KUME GUC CIKTI_ON : her kesitin en kotu karesi (V3'un Gercek 2'ye 3-14 piksel bandindaki en buyuk ayriligi), karsitlik 1,6x: oyun | V3 + hale koruyucusu | Ekstrapolasyon | Gercek 2"""
import sys,json,numpy as np,cv2
KM,g,on=sys.argv[1:4]; j=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L,n=j['W'],j['H'],j['L'],len(j['ad']); LU=np.float32((.2126,.7152,.0722)); V='/home/claude/genel/veri/'; C='/dev/shm/c9/'
m=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(n,L,4,H,W,4); r=lambda f:np.memmap(f,'u1','r').reshape(n,L,H,W,3); A,E,G=r(C+f'{KM}-H-S{g}.raw'),r(V+f'{KM}-E{g}.raw'),r(V+f'{KM}-G2.raw'); B=lambda z,s:cv2.GaussianBlur(z,(0,0),s); S=[]
for i in range(n):
    q=[]
    for t in range(2,L): d=((A[i,t].astype('f4')-G[i,t])@LU); z=np.abs(B(d,2.5)-B(d,14)); q.append(float(np.percentile(z,99.5)))
    t=2+int(np.argmax(q)); f=[np.array(m[i,t,0,:,:,:3]),np.array(A[i,t]),np.array(E[i,t]),np.array(G[i,t])]; k=np.mean([x.mean() for x in f]); f=[np.clip((x.astype('f4')-k)*1.6+118,0,255).astype('u1') for x in f]
    for x,a in zip(f,('oyun','V3+koruma','E','G2')): cv2.putText(x,f"{j['ad'][i][2:]} k{t} {a}",(6,18),0,.55,(255,255,0),1,cv2.LINE_AA)
    S.append(np.vstack([np.hstack(f[:2]),np.hstack(f[2:])])); print(j['ad'][i],'kare',t,'%.2f'%max(q))
for k in range(0,n,2): cv2.imwrite(f'{on}{k//2}.jpg',np.hstack(S[k:k+2])[...,::-1],[1,88])
