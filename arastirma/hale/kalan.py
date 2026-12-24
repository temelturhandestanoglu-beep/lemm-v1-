"""kalan.py CIKTI KUME HAM SUZ AD : cizgi olcusunde hala >6 kalan pikseller, buyutulmus (oyun|ham|suz), ve kac tanesi nerede"""
import json,sys,numpy as np,cv2
sys.argv,arg=[sys.argv[0],sys.argv[2],],sys.argv[1:]; import olc as O
out,KM,A,B,ad=arg; m,K,W,H,L=O.m,O.K,O.W,O.H,O.L; A,B=O.ac(A),O.ac(B); i=[q[2:] for q in O.j['ad']].index(ad); LU=O.LU; g=O.g; s_=[]
sys.path.insert(0,'/home/claude/sade/kaynak/tests/lemmylevni2'); import edge_line217 as T
tot=np.zeros(2,int); why={}
for t in range(2,L):
    k=K[i,t]>0; b=m[i,t,0,:,:,:3].astype('f4')@LU; dw=cv2.distanceTransform((~k).astype('u1'),cv2.DIST_L2,5); df=cv2.distanceTransform(k.astype('u1'),cv2.DIST_L2,5); ic=np.zeros((H,W),bool); ic[8:-8,8:-8]=1; wb=(dw>2.5)&(dw<9); fb=(df>2.5)&(df<9)
    F=[]
    for X in(A,B):
        o=X[i,t].astype('f4')@LU; Bg,Bo=g(b,wb,3.),g(o,wb,3.); Fg,Fo=g(b,fb,3.),g(o,fb,3.); ok=ic&(np.abs(Bg-Fg)>30); u=lambda z,p,q:np.maximum(0,z-np.maximum(p,q)); F.append(np.where(ok&(dw<2.4)&(df<2.4),np.maximum(0,u(o,Bo,Fo)-u(b,Bg,Fg)),0))
    tot+=[(F[0]>6).sum(),(F[1]>6).sum()]
    y0=b; near=np.stack([np.pad(b,7,'edge')[7+q[1]:7+q[1]+H,7+q[0]:7+q[0]+W] for q in T.NEAR]); lo=np.minimum(near.min(0),b); hi=np.maximum(near.max(0),b); gap=hi-lo; S=T.step(.25,.75,(near-lo)/np.maximum(gap,1e-6)); tn=np.abs(S-np.roll(S,-1,0)).sum(0); far=np.stack([np.pad(b,7,'edge')[7+q[1]:7+q[1]+H,7+q[0]:7+q[0]+W] for q in T.FAR]); S2=T.step(.25,.75,(far-lo)/np.maximum(gap,1e-6)); tf=np.abs(S2-np.roll(S2,-1,0)).sum(0); wbx=T.step(.78,.92,(far-lo)/np.maximum(gap,1e-6)).sum(0)
    for y,x in np.argwhere(F[1]>6):
        n='yakin' if tn[y,x]>2.6 else 'uzak' if tf[y,x]>2.9 else 'parlak yan yok' if wbx[y,x]<1 else 'acik/duzey'; why[n]=why.get(n,0)+1
    if t in(3,5):
        P=np.argwhere(F[1]>6); al=[]
        for q in P:
            if all(np.abs(q-z).max()>26 for z in al): al.append(q)
        for y,x in al[:4]:
            y=int(np.clip(y,18,H-18)); x=int(np.clip(x,24,W-24)); z=np.s_[y-18:y+18,x-24:x+24]; r=[cv2.resize(np.array(q[z]),None,fx=6,fy=6,interpolation=0) for q in(m[i,t,0,:,:,:3],A[i,t],B[i,t])]; n=cv2.resize(((F[1][z]>6)*255).astype('u1'),None,fx=6,fy=6,interpolation=0); r.append(np.dstack([n]*3)); s_.append(np.hstack(r))
print(ad,'>6 ham/suz',tot,why); cv2.imwrite(out,np.vstack(s_[:6])[...,::-1],[1,92])
