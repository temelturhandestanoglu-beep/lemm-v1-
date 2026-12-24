"""enkotu.py CIKTI KUME HAM SUZ [adet] : en cok degisen yerler: oyun | ham | suz (6x)"""
import json,sys,numpy as np,cv2
out,KM,A,B=sys.argv[1:5]; N=int(sys.argv[5]) if len(sys.argv)>5 else 12; j=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L,n=j['W'],j['H'],j['L'],len(j['ad']); m=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(n,L,4,H,W,4); A,B=[np.memmap('/dev/shm/c9/'+f,'u1','r').reshape(n,L,H,W,3) for f in(A,B)]; LU=np.float32((.2126,.7152,.0722)); c=[]
for i in range(n):
    d=np.abs((A[i,3].astype('f4')-B[i,3])@LU); q=cv2.boxFilter(d,-1,(24,18),normalize=False)
    for _ in range(max(1,int(np.ceil(N/n)))): y,x=np.unravel_index(q.argmax(),q.shape); c.append((q[y,x],i,y,x)); q[max(0,y-40):y+40,max(0,x-50):x+50]=0
c=sorted(c,reverse=True)[:N]; s=[]
for _,i,y,x in c:
    y=int(np.clip(y,18,H-18)); x=int(np.clip(x,24,W-24)); r=np.hstack([cv2.resize(z[y-18:y+18,x-24:x+24],None,fx=6,fy=6,interpolation=0) for z in(m[i,3,0,:,:,:3],A[i,3],B[i,3])]); cv2.putText(r:=np.array(r),j['ad'][i][2:],(4,14),0,.45,(255,255,0),1,cv2.LINE_AA); s.append(cv2.copyMakeBorder(r,2,2,2,2,0))
cv2.imwrite(out,np.vstack([np.hstack(s[k:k+2]) for k in range(0,len(s)//2*2,2)])[...,::-1],[1,93])
