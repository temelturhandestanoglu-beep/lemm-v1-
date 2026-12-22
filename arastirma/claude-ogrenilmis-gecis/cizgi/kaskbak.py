"""kaskbak.py : kask sahnesinde ekran ciktisi - girdi (agin gorunur katkisi), acilan duvarda. Yalniz yerel onizleme."""
import sys,numpy as np,cv2,json
W,H,L=640,384,14; P=W*H; K=P*4*2+P*4+P*4          # renk, renk, mv(2xf2), derinlik
ad=sys.argv[2].split(','); s=int(sys.argv[1]); ts=[int(x) for x in sys.argv[3].split(',')]; on=sys.argv[4] if len(sys.argv)>4 else 'kk'
g=np.memmap('/dev/shm/kask.bin','u1','r').reshape(-1,K)
def gir(t): return np.frombuffer(g[s*L+t,:P*4].tobytes(),'u1').reshape(H,W,4)[...,:3].astype('f4')
import os
def cik(a,t):
    for u in('.raw','.raw.yarim'):
        f=f'/dev/shm/{on}-{a}{u}'
        if os.path.exists(f):
            m=np.memmap(f,'u1','r'); b=P*3; i=s*L+t
            if m.size>=(i+1)*b: return m[i*b:(i+1)*b].reshape(H,W,3).astype('f4')
    return None
if __name__=='__main__':
    R=[]
    for t in ts:
        r=[]
        for a in ad:
            c=cik(a,t); 
            if c is None: c=np.zeros((H,W,3),'f4')
            q=np.clip((c-gir(t))*4+128,0,255) if '--fark' in sys.argv else np.clip(c*(2.2 if '--ac' in sys.argv else 1),0,255)
            q=q[:, :].astype('u1')[...,::-1].copy(); cv2.putText(q,f'{a} k{t}',(6,20),0,.6,(0,255,255),2); r.append(q)
        R.append(np.hstack(r))
    cv2.imwrite('/dev/shm/vid/kaskbak.png',np.vstack(R)); print(np.vstack(R).shape)
