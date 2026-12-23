"""enkotu.py KUME GUC sahneler [gain] : her sahnede lekenin en kotu karesi, karsitlik artirilmis: oyun | Gercek 2 | Ekstrapolasyon | ilk Sade | onceki paket | yeni"""
import sys,json,numpy as np,cv2
KM,g,sah=sys.argv[1],sys.argv[2],[int(x) for x in sys.argv[3].split(',')]; kaz=float(sys.argv[4]) if len(sys.argv)>4 else 3.; olcu=sys.argv[5] if len(sys.argv)>5 else 'leke'; Y=sys.argv[6] if len(sys.argv)>6 else 'y1'
j=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L=j['W'],j['H'],j['L']; n=len(j['ad']); m=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(n,L,4,H,W,4); K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(n,L,H,W); Z=json.load(open(f'sinav7-{KM}.json')); S=[]
F=[f'cik/{KM}-G2.raw',f'cik/{KM}-E{g}.raw',f'cik/{KM}i-S{g}.raw',f'cik/{KM}-S{g}.raw',f'cik/{KM}-{Y}-S{g}.raw']; R=[np.memmap(f,'u1','r').reshape(n,L,H,W,3) for f in F]
for i in sah:
    z=[x if x is not None else -1 for x in Z[f'Y:{g}|{j["ad"][i][2:]}'][olcu]]; t=int(np.argmax(z)); a=[np.array(m[i,t,0,:,:,:3])]+[np.array(r[i,t]) for r in R]; k=K[i,t]>0; xs=np.where(k.any(0))[0]; c=int(np.clip((xs.min()+xs.max())//2,160,W-160)); y0=40; du=~cv2.dilate(k.astype('u1'),np.ones((9,9),'u1')).astype(bool)
    b=a[0].astype('f4'); o=np.median(b[du],0); q=[]
    for x in a:
        x=x.astype('f4'); q.append(((x-np.median(x[du],0))*kaz+128).clip(0,255)[y0:y0+300,c-160:c+160])
    s=np.hstack(q).astype('u1'); cv2.putText(s,f'{j["ad"][i][2:]} {t}. kare',(6,16),0,.5,(255,255,0),1); S.append(s)
q=np.vstack(S)[...,::-1]; k=min(1.,1900/q.shape[1]); cv2.imwrite('/tmp/ek.png',cv2.resize(q,None,fx=k,fy=k,interpolation=cv2.INTER_AREA)); print(q.shape)
