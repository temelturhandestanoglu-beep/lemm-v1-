"""oran2.py KUME AD : oran.py'nin urun kuraliyla hali: sorulan her acilmis piksel (parlaklik farki 0,09/9'dan cok, renkler uymuyor ya da yerinde); renk farki sarti yok. 4 pikselde bir."""
import sys,numpy as np,cv2; sys.path.insert(0,'/home/claude/hayalet/iz2'); from halka import *
km,ad=sys.argv[1:3]; G=sys.argv[3] if len(sys.argv)>3 else '23'; J,W,H,L,B,K=yukle(km); LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4'); ss=lambda a,b,x:(lambda q:q*q*(3-2*q))(np.clip((x-a)/(b-a),0,1))
gor=lambda z,vx,vy,b=0:cv2.remap(z,xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=b)
def oranlar(i,g):
    O=np.memmap(f'/dev/shm/h/{km}-{ad}-S{g}.raw','u1','r').reshape(-1,L,H,W,3); R=[]
    for t in range(1,L):
        vx,vy=J['yol'][J['ad'][i]][t]; Cp=np.asarray(B[i,t-1,0]).reshape(H,W,4)[...,:3].astype('f4'); C=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4'); D=gor((O[i,t-1].astype('f4')-Cp)@LU,vx,vy); fg=gor((K[i,t-1]>0).astype('u1'),vx,vy)>0; fig=K[i,t]>0; ic=np.zeros((H,W),bool); ic[max(0,-vy):H-max(vy,0),max(0,-vx):W-max(vx,0)]=1
        P=gor(Cp,vx,vy); c,p,s=C/255,P/255,Cp/255; bl=lambda z:cv2.blur(z@LU,(3,3)); l,pm,yr=bl(c),bl(p),bl(s); em,es=np.abs(l-pm),np.abs(l-yr); st=ss(0,.03,em-es); e=np.abs(c-(p*(1-st[...,None])+s*st[...,None])).max(2); ed=(cv2.dilate(c,np.ones((3,3)))-cv2.erode(c,np.ones((3,3))))@LU
        looks=1-np.maximum(ss(.025,.10,np.minimum(es,em)),ss(.04,.15,e-.18*ed)); ac=fg&~fig&ic&(np.abs(l-pm)>.01)&((looks<1)|(st>0)); ac[1::2]=0; ac[:,1::2]=0; y,x=np.nonzero(ac)
        if len(y)<8: R.append((len(y),np.nan)); continue
        vis=~fg&~fig&ic&(np.abs(P-C).max(2)<=.12*255); m=np.zeros((3,len(y)),'f8')
        for dx,dy,w_ in HAL:
            a,b=y+dy,x+dx; ok=(a>=0)&(a<H)&(b>=0)&(b<W); a,b=np.clip(a,0,H-1),np.clip(b,0,W-1); w=(ok&vis[a,b])*w_; d=D[a,b]; m+=np.stack([w,w*d,w*d*d])
        sd=np.sqrt(np.maximum(m[2]/np.maximum(m[0],1e-4)-(m[1]/np.maximum(m[0],1e-4))**2,0)); R.append((len(y),)+tuple(float(((1-ss(a,b,sd))*(m[0]>=2)).mean()) for a,b in((1.5,2.5),(2,3),(2.5,3.5))))
    return R
if __name__=='__main__':
    for i in range(0,len(J['ad']),2):
        for g in G:
            R=oranlar(i,g); print(f"{J['ad'][i]:9s} {g},00 "+' '.join(f'{r[0]:5d}:'+('  -  ' if len(r)<3 else '/'.join(f'{100*q:.0f}' for q in r[1:])) for r in R))
