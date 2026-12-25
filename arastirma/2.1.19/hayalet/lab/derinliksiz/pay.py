import json,sys,numpy as np,cv2
KM=sys.argv[1]; J=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L=640,384,12; N=W*H; LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4'); B=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(-1,L,4,N*4)
for i,a in enumerate(J['ad']):
    r=[]
    for t in range(2,L):
        f,o=[np.asarray(B[i,q,0]).reshape(H,W,4)[...,:3].astype('f4')@LU/255 for q in(t,t-1)]; mv=np.frombuffer(B[i,t,2].tobytes(),'<f2').reshape(H,W,2).astype('f4'); k=np.ones((3,3),'f4'); sf,so=cv2.filter2D(f,-1,k),cv2.filter2D(o,-1,k)
        was=cv2.remap(so,xx+mv[...,0],yy+mv[...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); em,es=np.abs(sf-was),np.abs(sf-so); r.append(((em>.09)&(np.minimum(em,es)>.135)).mean()*100)
    print(f'{a:12s} kuralin soruldugu piksel: ort %{np.mean(r):.1f}, en cok %{max(r):.1f}')
