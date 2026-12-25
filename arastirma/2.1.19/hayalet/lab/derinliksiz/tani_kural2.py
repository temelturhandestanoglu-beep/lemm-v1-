"""tani_kural2.py KUME SAHNE.. : bulunan / yanlis alarm, ayar ayar. Yanlis alarm: figurun kenardan 3 pikselden cok ici ve hic ortulmemis duvar (yas>1, figurden 3 piksel uzak)."""
import json,sys,numpy as np,cv2
KM=sys.argv[1]; J=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L=640,384,12; N=W*H; LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4')
B=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(-1,L,4,N*4); K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(-1,L,H,W)
WAYS=np.array([(1,0),(-1,0),(0,1),(0,-1),(.7,.7),(-.7,-.7),(.7,-.7),(-.7,.7)],'f4')
AY={'c2':(.2,1.5,1.5,6,2.1),'ust4':(.2,4.,1.5,6,2.1),'ust4 alt.15':(.15,4.,1.5,6,2.1),'ust4 r2':(.2,4.,2.,6,2.1),'ust4 5halka':(.2,4.,1.5,5,2.1),'ust4 4halka x3':(.2,4.,1.5,4,3.),'ust4 alt.3':(.3,4.,1.5,6,2.1)}
top={a:np.zeros(6) for a in AY}
for SA in sys.argv[2:]:
    i=J['ad'].index(SA)
    for t in range(2,L):
        f=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4')@LU/255; o=np.asarray(B[i,t-1,0]).reshape(H,W,4)[...,:3].astype('f4')@LU/255; mv=np.frombuffer(B[i,t,2].tobytes(),'<f2').reshape(H,W,2).astype('f4')
        kw=np.ones((3,3),'f4'); sf=cv2.filter2D(f,-1,kw,borderType=cv2.BORDER_REPLICATE); so=cv2.filter2D(o,-1,kw,borderType=cv2.BORDER_REPLICATE); was=cv2.remap(so,xx+mv[...,0],yy+mv[...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
        vx,vy=J['yol'][SA][t]; onc=(K[i,t-1]>0).astype('u1'); geldi=cv2.remap(onc,xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT)>0; yakin=cv2.remap(cv2.dilate(onc,np.ones((5,5),'u1')),xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT)>0; fig=K[i,t]>0
        d=cv2.distanceTransform((~fig).astype('u1'),cv2.DIST_L2,5); ici=cv2.erode(fig.astype('u1'),np.ones((7,7),'u1'))>0; ac=geldi&(d>2.5); duv=~yakin&(d>3); fark=np.abs(sf-was)>.09; q0x,q0y=xx+.5+mv[...,0],yy+.5+mv[...,1]; ek=(q0x>=0)&(q0x<=W)&(q0y>=0)&(q0y<=H)
        P=np.argwhere(fark&ek&(ac|ici|duv)); tip=np.where(ac[P[:,0],P[:,1]],0,np.where(ici[P[:,0],P[:,1]],1,2))
        def goes(p): c=np.clip(p,0,[W-.001,H-.001]).astype(int); return mv[c[...,1],c[...,0]]
        p=P[:,::-1].astype('f4')+.5; v=mv[P[:,0],P[:,1]]; q=p+v; other=1+.05*np.linalg.norm(v,axis=1); w0=was[P[:,0],P[:,1]]; o0=sf[P[:,0],P[:,1]]
        for a,(lo,hi,rz,nh,gr) in AY.items():
            bul=np.zeros(len(P),bool); reach=3.
            for r in range(nh):
                for k in range(8):
                    u=goes(p+reach*WAYS[k]); ok=np.linalg.norm(u-v,axis=1)>=other; b=goes(q-u); ua=np.where((np.linalg.norm(b-v,axis=1)>=other)[:,None],b,u); kir=np.zeros(len(P),bool)
                    for dd in ((0,0),(-1,-1),(1,-1),(-1,1),(1,1)):
                        s=q-ua+np.array(dd,'f4'); it=goes(s); g=ok&~kir&~bul&(np.linalg.norm(it-v,axis=1)>=other)&(np.linalg.norm(s+it-q,axis=1)<=rz)&(s>=0).all(1)&(s<=[W,H]).all(1)
                        c=np.clip(s,0,[W-1,H-1]).astype(int); su=sf[c[:,1],c[:,0]]; sh=(w0-o0)/np.where(np.abs(su-o0)<1e-4,1e-4,su-o0); bul|=g&(sh>lo)&(sh<hi); kir|=g
                reach*=gr
            for z in range(3): top[a][z]+=(bul&(tip==z)).sum(); top[a][3+z]+=(tip==z).sum() if z==0 else {1:ici.sum(),2:duv.sum()}[z]
for a,x in top.items(): print(f'{a:16s} acilan yerin %{100*x[0]/x[3]:.1f} bulundu; yanlis alarm: figurun ici %{100*x[1]/x[4]:.2f}, duvar %{100*x[2]/x[5]:.3f}')
