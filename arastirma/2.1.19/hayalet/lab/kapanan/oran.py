"""oran.py KUME AD [G..] : kare kare, acilan (ve figurden farkli) yerin kacta kacinda cevre NR artisinda anlasiyor. Artislar gecen karenin, oyunun karesi bu kare (golgelendiricinin gorecegi)."""
import sys,numpy as np,cv2; sys.path.insert(0,'/home/claude/hayalet/iz2'); from halka import *
km,ad=sys.argv[1:3]; J,W,H,L,B,K=yukle(km); LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4'); ss=lambda a,b,x:(lambda q:q*q*(3-2*q))(np.clip((x-a)/(b-a),0,1))
gor=lambda z,vx,vy,b=0:cv2.remap(z,xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=b)
KUR={'halka.5-1.5,benzer1-2,genel3-4.5':((.5,1.5),(1,2),(3,4.5)),'genel1.5-2.5':((-2,-1),(900,901),(1.5,2.5)),'genel2-3':((-2,-1),(900,901),(2,3)),'genel2.5-3.5':((-2,-1),(900,901),(2.5,3.5)),'genel3-4.5':((-2,-1),(900,901),(3,4.5)),'halka1-2,genel2-3':((1,2),(900,901),(2,3))}
for i in range(0,len(J['ad']),2):
    for g in '23':
        O=np.memmap(f'/dev/shm/h/{km}-{ad}-S{g}.raw','u1','r').reshape(-1,L,H,W,3); R={k:[] for k in KUR}; N=[]
        for t in range(1,L):
            vx,vy=J['yol'][J['ad'][i]][t]; Cp=np.asarray(B[i,t-1,0]).reshape(H,W,4)[...,:3].astype('f4'); C=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4'); D=gor((O[i,t-1].astype('f4')-Cp)@LU,vx,vy); fg=gor((K[i,t-1]>0).astype('u1'),vx,vy)>0; fig=K[i,t]>0; ic=np.zeros((H,W),bool); ic[max(0,-vy):H-max(vy,0),max(0,-vx):W-max(vx,0)]=1
            P=gor(Cp,vx,vy); pm=cv2.blur(P@LU,(3,3)); l=cv2.blur(C@LU,(3,3)); far=ss(30,45,np.abs((pm-l)[...,None]+(P-C)-((P-C)@LU)[...,None]).max(2)); ac=fg&~fig&ic&(far>0); y,x=np.nonzero(ac); N.append(len(y))
            if len(y)<16: [R[k].append(np.nan) for k in KUR]; continue
            vis=~fg&~fig&ic&(np.abs(P-C).max(2)<=.12*255); m=np.zeros((3,len(y)),'f8'); q=m.copy()
            for dx,dy,p in HAL:
                a,b=y+dy,x+dx; ok=(a>=0)&(a<H)&(b>=0)&(b<W); a,b=np.clip(a,0,H-1),np.clip(b,0,W-1); ok&=vis[a,b]; d=D[a,b]; e=(C[a,b]-C[y,x])/255; w=ok*p; z=w*np.exp(-(e*e).sum(1)/.0016); m+=np.stack([w,w*d,w*d*d]); q+=np.stack([z,z*d,z*d*d])
            sd=lambda m:np.sqrt(np.maximum(m[2]/np.maximum(m[0],1e-4)-(m[1]/np.maximum(m[0],1e-4))**2,0)); sa,sl=sd(m),sd(q); fa=far[y,x]
            for k,(h,b,gn) in KUR.items(): R[k].append(float((ss(*h,q[0])*(1-ss(*b,sl))*(1-ss(*gn,sa))*(m[0]>=2)*fa).sum()/fa.sum()))
        print(f"{J['ad'][i]:9s} {g},00 n="+' '.join(f'{n:5d}' for n in N)); [print(f'    {k:34s}'+' '.join(f'{100*r:5.0f}' for r in v)) for k,v in R.items()]
