"""seri.py KUME SAHNE t,t.. F,F.. x0,x1,y0,y1 gain : her kare kendi ortancasina gore, sutunlar: oyun + dosyalar"""
import sys,json,numpy as np,cv2
KM,i,ts,F,kt=sys.argv[1],int(sys.argv[2]),[int(x) for x in sys.argv[3].split(',')],sys.argv[4].split(','),[int(x) for x in sys.argv[5].split(',')]; g=float(sys.argv[6]) if len(sys.argv)>6 else 3
j=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L=j['W'],j['H'],j['L']; n=len(j['ad']); m=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(n,L,4,H,W,4); K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(n,L,H,W); R=[np.memmap(f'cik/{f}.raw','u1','r').reshape(n,L,H,W,3) for f in F]; x0,x1,y0,y1=kt; S=[]
for t in ts:
    du=~cv2.dilate((K[i,t]>0).astype('u1'),np.ones((9,9),'u1')).astype(bool); a=[np.array(m[i,t,0,:,:,:3]).astype('f4')]+[np.array(r[i,t]).astype('f4') for r in R]; S.append(np.hstack([((x-np.median(x[du],0))*g+128).clip(0,255)[y0:y1,x0:x1] for x in a]))
q=np.vstack(S).astype('u1')[...,::-1]; k=min(1.,1900/q.shape[1]); cv2.imwrite('/tmp/yk.png',cv2.resize(q,None,fx=k,fy=k,interpolation=cv2.INTER_AREA)); print(q.shape)
