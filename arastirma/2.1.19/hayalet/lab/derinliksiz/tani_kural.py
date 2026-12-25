"""tani_kural.py KUME SAHNE : 'gizliydi' kuralinin numpy karsiligi; gercek acilan yere (yas 1) gore kac piksel bulunuyor, bulunmayan nerede"""
import json,sys,numpy as np,cv2
KM,SA=sys.argv[1:3]; J=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L=640,384,12; i=J['ad'].index(SA); N=W*H
B=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(-1,L,4,N*4); K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(-1,L,H,W); LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4')
WAYS=np.array([(1,0),(-1,0),(0,1),(0,-1),(.7,.7),(-.7,-.7),(.7,-.7),(-.7,.7)],'f4')
top=[0]*6
for t in range(2,L):
    f=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4')@LU/255; o=np.asarray(B[i,t-1,0]).reshape(H,W,4)[...,:3].astype('f4')@LU/255; mv=np.frombuffer(B[i,t,2].tobytes(),'<f2').reshape(H,W,2).astype('f4')
    if t==2: print('mv ornek',mv[200,20],mv[200,320], J['yol'][SA][t])
    kw=np.ones((3,3),'f4'); sf=cv2.filter2D(f,-1,kw,borderType=cv2.BORDER_REPLICATE); so=cv2.filter2D(o,-1,kw,borderType=cv2.BORDER_REPLICATE)
    qx,qy=xx+mv[...,0],yy+mv[...,1]; was=cv2.remap(so,qx,qy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); own=sf
    vx,vy=J['yol'][SA][t]; onc=(K[i,t-1]>0).astype('u1'); geldi=cv2.remap(onc,xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT)>0; fig=K[i,t]>0; ac=geldi&~fig
    P=np.argwhere(ac&(np.abs(own-was)>.09)); 
    def goes(p): c=np.clip(p,0,[W-.001,H-.001]).astype(int); return mv[c[...,1],c[...,0]]
    p=P[:,::-1].astype('f4')+.5; v=mv[P[:,0],P[:,1]]; q=p+v; other=1+.05*np.linalg.norm(v,axis=1); w0=was[P[:,0],P[:,1]]; o0=own[P[:,0],P[:,1]]; bul=np.zeros(len(P),bool); neden=np.zeros(len(P),int)
    reach=3.
    for r in range(6):
        for k in range(8):
            u=goes(p+reach*WAYS[k]); ok=np.linalg.norm(u-v,axis=1)>=other; a=goes(q-u); ua=np.where((np.linalg.norm(a-v,axis=1)>=other)[:,None],a,u); neden=np.maximum(neden,ok*1); kir=np.zeros(len(P),bool)
            for d in ((0,0),(-1,-1),(1,-1),(-1,1),(1,1)):
                s=q-ua+np.array(d,'f4'); it=goes(s); g=ok&~kir&(np.linalg.norm(it-v,axis=1)>=other)&(np.linalg.norm(s+it-q,axis=1)<=1.5)&(s>=0).all(1)&(s<=[W,H]).all(1); neden=np.maximum(neden,g*2)
                c=np.clip(s,0,[W-1,H-1]).astype(int); su=sf[c[:,1],c[:,0]]; sh=(w0-o0)/np.where(np.abs(su-o0)<1e-4,1e-4,su-o0); bul|=g&(sh>.2)&(sh<1.5); kir|=g
        reach*=2.1
    d=cv2.distanceTransform((~fig).astype('u1'),cv2.DIST_L2,5)[P[:,0],P[:,1]]; m=~bul
    mvw=np.linalg.norm(v-np.array([vx,vy]),axis=1)>.5
    print(f"kare {t}: acilan {int(ac.sum()):5d}, renk farkli {len(P):5d}, bulunan %{100*bul.mean() if len(P) else 0:5.1f}; bulunmayan {int(m.sum()):4d}: vektoru duvarinki degil {int((m&mvw).sum()):4d}, aday yok {int((m&(neden==0)).sum())}, eslesme yok {int((m&(neden==1)).sum())}, renk {int((m&(neden==2)).sum())}; figure uzaklik ort {d[m].mean() if m.any() else 0:.1f}")
    # yanlis alarm: figurun ici ve hic ortulmemis duvar
