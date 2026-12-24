"""benek.py KUME HAM AD=SUZ.. : suzgecin DOGURDUGU tek piksellik benek (yeni) ve SILDIGI (giden): piksel - 3x3 ortancasi; yeni: >=8 ve hamdakinden 6 fazla. Milyon pikselde"""
import json,sys,numpy as np,cv2
KM=sys.argv[1]; j=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L,n=j['W'],j['H'],j['L'],len(j['ad']); LU=np.float32((.2126,.7152,.0722)); op=lambda f:np.memmap('/dev/shm/c9/'+f,'u1','r').reshape(n,L,H,W,3); A=op(sys.argv[2])
R=lambda z:z-cv2.medianBlur(z,3)
for q in sys.argv[3:]:
    a,f=q.split('='); B=op(f); r=[]
    for i in range(n):
        y=g=k_=0
        for t in range(1,L): p,s=A[i,t].astype('f4')@LU,B[i,t].astype('f4')@LU; P_,S_=R(p),R(s); u,v=np.abs(P_),np.abs(S_); k_+=((v>=8)&(v>u+6)&(S_<0)).sum(); y+=((v>=8)&(v>u+6)).sum(); g+=((u>=8)&(u>v+6)).sum()
        r.append((y,g,k_))
    k=1e6/((L-1)*H*W); print(f'{a:8s}',' '.join('%s %3.0f(%.0f)/%-3.0f'%(j['ad'][i][2:8],x*k,q_*k,z*k) for i,(x,z,q_) in enumerate(r)),'| TOPLAM yeni %.0f giden %.0f yeni koyu %.1f'%tuple(np.mean(r,0)*k))
