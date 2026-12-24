import sys,numpy as np
k,n,W,H,x=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),sys.argv[5]; T='/dev/shm/karma/'; oz=lambda a:[l.split() for l in open(f'{T}{a}-{k}.oz')]
A=np.memmap(f'{T}00-{k}.rgb','u1',mode='r').reshape(n,H,W,3); P=oz('00'); y=[int(p[3]) for p in P]; b=W*H*3; r=[]; f=mx=0; baska=0
with open(T+'boru','rb',buffering=0) as g:
    for t in range(n):
        q=bytearray()
        while len(q)<b:
            z=g.read(b-len(q))
            if not z: print('boru erken bitti, kare',t); sys.exit(1)
            q+=z
        e=np.abs(A[t].astype('i2')-np.frombuffer(q,'u1').reshape(H,W,3)); w=e.max(-1)
        if x=='23': f+=int((e>0).sum()); mx=max(mx,int(e.max()))
        elif y[t] in(1,2): r.append((e.mean(),100*(w>2).mean(),100*(w>4).mean()))
        else: baska+=int((e>0).sum())
import time; time.sleep(1); Q=oz(x); ag=sum(p[4:]==q[4:] and p[1]==q[1] for p,q in zip(P,Q))
if x=='23':
    print('kare',n,'| yontem degisimi',sum(a!=b_ for a,b_ in zip(y,y[1:])),'| gecis turu',len({(a,b_) for a,b_ in zip(y,y[1:]) if a!=b_}),'/ 20 | yontem basina kare',np.bincount(y,minlength=5))
    print('V2 ile V3 yer degistirince: farkli deger',f,'/',A.size,', en cok',mx,'| aga giren resim ayni',ag,'/',n)
else:
    r=np.array(r); print('V1 ile V2 yer degistirince (%d kare): ort %.3f, >2 ort %%%.3f en kotu kare %%%.2f, >4 ort %%%.3f en kotu %%%.2f | oteki yontemlerde farkli deger %d | aga giren resim ayni %d / %d'%(len(r),r[:,0].mean(),r[:,1].mean(),r[:,1].max(),r[:,2].mean(),r[:,2].max(),baska,ag,n))
