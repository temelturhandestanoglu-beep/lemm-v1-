import sys,numpy as np,cv2
H,W,L=384,640,12; m=np.memmap('/dev/shm/gi.bin','u1','r').reshape(1,L,4,H,W,4); LU=np.float32([.2126,.7152,.0722]); K=np.fromfile('/dev/shm/gi.bin.kat','u1').reshape(L,H,W); o=lambda f:np.memmap(f'/home/claude/renk/cik/{f}.raw','u1','r').reshape(L,H,W,3)
print('kare      '+' '.join('%10d'%t for t in range(3,12)))
for f in sys.argv[1:]:
    r=[]
    for t in range(3,12):
        du=~cv2.dilate((K[t]>0).astype('u1'),np.ones((9,9),'u1')).astype(bool); b=m[0,t,0,:,:,:3].astype('f4'); d=(o(f)[t].astype('f4')-b); g=(o('gi-G2')[t].astype('f4')-b); e=cv2.GaussianBlur(d-g,(0,0),4.); r.append('%5.1f/%4.1f'%(d[du].mean(),np.std((e@LU)[du])))
    print('%-10s'%f,' '.join(r))
