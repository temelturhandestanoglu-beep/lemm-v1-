"""doku.py KUME SAHNE.. : soruyu yerel dokuya gore kismak: |own-was|/9 > c * (3x3 parlaklik araligi). Sorulan piksel payi ve gercekten acilan yerin (figurun az once durdugu, gecmisi uymayan) sorulan payi, c'ye gore."""
import json,sys,numpy as np,cv2
KM=sys.argv[1]; J=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L=640,384,12; N=W*H; LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4')
B=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(-1,L,4,N*4); K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(-1,L,H,W); C=(0,.1,.15,.2,.3,.4); k3=np.ones((3,3),'u1'); kw=np.ones((3,3),'f4')
print('sahne     '+' '.join(f'c={c:<4}: sor%  acilan%' for c in C))
for SA in sys.argv[2:]:
    i=J['ad'].index(SA); S=np.zeros((len(C),3))
    for t in range(2,L):
        F=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4')/255; O=np.asarray(B[i,t-1,0]).reshape(H,W,4)[...,:3].astype('f4')/255; mv=np.frombuffer(B[i,t,2].tobytes(),'<f2').reshape(H,W,2).astype('f4'); f,o=F@LU,O@LU
        sf=cv2.filter2D(f,-1,kw,borderType=cv2.BORDER_REPLICATE); so=cv2.filter2D(o,-1,kw,borderType=cv2.BORDER_REPLICATE); m=lambda z:cv2.remap(z,xx+mv[...,0],yy+mv[...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); was,pq=m(so),m(O)
        hi=np.dstack([cv2.dilate(F[...,c],k3) for c in range(3)]); lo=np.dstack([cv2.erode(F[...,c],k3) for c in range(3)]); edge=(hi-lo)@LU; em,es=np.abs(sf-was)/9,np.abs(sf-so)/9; renk=np.abs(F-pq).max(-1); kutu=np.maximum(pq-hi,lo-pq).max(-1); looks=(np.minimum(em,es)>.015)|(renk-.18*edge>.04)|(kutu>.02)
        vx,vy=J['yol'][SA][t]; onc=(K[i,t-1]>0).astype('u1'); geldi=cv2.remap(onc,xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT)>0; d=cv2.distanceTransform((K[i,t]==0).astype('u1'),cv2.DIST_L2,5); ac=geldi&(d>2.5); sor=looks&(em>.01)
        for j,c in enumerate(C): s=sor&(em>c*edge); S[j]+=s.sum()/N,(s&ac).sum(),(sor&ac).sum()
    print(f'{SA:9s} '+' '.join(f'       {100*S[j,0]/(L-2):5.1f}   {100*S[j,1]/max(S[j,2],1):5.1f} ' for j in range(len(C))))
