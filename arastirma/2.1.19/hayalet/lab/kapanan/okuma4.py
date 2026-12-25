"""okuma4.py KUME [fark kodu] : okuma.py, butun sahneler; renk farki esigi (0: eski secenek) ve cevreye bakisin okumalari eklenmis. kural (hidden) piksel basina kac doku okumasi yapiyor? Donguyu il.comp'taki gibi yurutur; renk sinamalari (looks) il.comp'takiyle ayni esiklerle, onceki kare iki dogrusal ornekle."""
import json,sys,numpy as np,cv2
KM=sys.argv[1]; J=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L=640,384,12; N=W*H; LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4')
B=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(-1,L,4,N*4); WAYS=np.array([(1,0),(-1,0),(0,1),(0,-1),(.7,.7),(-.7,-.7),(.7,-.7),(-.7,.7)],'f4')
FE=float(sys.argv[2]) if len(sys.argv)>2 else 0.
print(f'fark esigi {FE:.0f} kod\nsahne      sorulan %   gizliydi %   okuma/piksel  en cok')
for SA in J['ad'][::2]:
    i=J['ad'].index(SA); so_=[]; ok_=[]; gz=[]; ms=0
    for t in range(2,L):
        f=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4')@LU/255; o=np.asarray(B[i,t-1,0]).reshape(H,W,4)[...,:3].astype('f4')@LU/255; mv=np.frombuffer(B[i,t,2].tobytes(),'<f2').reshape(H,W,2).astype('f4')
        kw=np.ones((3,3),'f4'); sf=cv2.filter2D(f,-1,kw,borderType=cv2.BORDER_REPLICATE); so=cv2.filter2D(o,-1,kw,borderType=cv2.BORDER_REPLICATE); was=cv2.remap(so,xx+mv[...,0],yy+mv[...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
        F=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4')/255; O=np.asarray(B[i,t-1,0]).reshape(H,W,4)[...,:3].astype('f4')/255; pq=cv2.remap(O,xx+mv[...,0],yy+mv[...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); k3=np.ones((3,3),'u1')
        hi=np.dstack([cv2.dilate(F[...,c],k3) for c in range(3)]); lo=np.dstack([cv2.erode(F[...,c],k3) for c in range(3)]); em,es=np.abs(sf-was)/9,np.abs(sf-so)/9; renk=np.abs(F-pq).max(-1); kutu=np.maximum(pq-hi,lo-pq).max(-1); looks=(np.minimum(em,es)>.015)|(renk-.18*((hi-lo)@LU)>.04)|(kutu>.02)
        q0x,q0y=xx+.5+mv[...,0],yy+.5+mv[...,1]; dl=(was-sf)/9; uu=pq-F; far=np.abs(dl[...,None]+uu-(uu@LU)[...,None]).max(-1)>FE/255; P=np.argwhere(looks&(far if FE else True)&(np.abs(sf-was)>.09)&(q0x>=0)&(q0x<=W)&(q0y>=0)&(q0y<=H)); n=len(P); so_.append(n/N)
        if not n: continue
        def goes(p): c=np.clip(p,0,[W-.001,H-.001]).astype(int); return mv[c[...,1],c[...,0]]
        p=P[:,::-1].astype('f4')+.5; v=mv[P[:,0],P[:,1]]; q=p+v; other=1+.05*np.linalg.norm(v,axis=1); w0=was[P[:,0],P[:,1]]; o0=sf[P[:,0],P[:,1]]; can=np.ones(n,bool); ok=np.zeros(n); reach=3.
        for look in range(-1,48):
            if look>0 and look%8==0: reach*=2.5
            u=goes(q if look<0 else p+reach*WAYS[look&7]); ok[can]+=1; fa=can&(np.linalg.norm(u-v,axis=1)>=other); ok[fa]+=1
            b=goes(q-u); ua=np.where((np.linalg.norm(b-v,axis=1)>=other)[:,None],b,u); ac=fa.copy()
            for dd in ((0,0),(-1,-1),(1,-1),(-1,1),(1,1)):
                s=q-ua+np.array(dd,'f4'); it=goes(s); ok[ac]+=1; g=ac&(np.linalg.norm(it-v,axis=1)>=other)&(np.linalg.norm(s+it-q,axis=1)<=1.5)&(s>=0).all(1)&(s<=[W,H]).all(1); ok[g]+=9
                c=np.clip(s,0,[W-1,H-1]).astype(int); su=sf[c[:,1],c[:,0]]; sh=(w0-o0)/np.where(np.abs(su-o0)<1e-4,1e-4,su-o0); can&=~(g&(sh>.25)&(sh<4.)); ac&=~g
            if not can.any(): break
        ok[~can]+=0 if not FE else 30; ok_.append(ok.sum()/N); gz.append((~can).sum()/N); ms=max(ms,ok.max())
    print(f'{SA:10s} {100*np.mean(so_):6.2f}      {100*np.mean(gz) if gz else 0:8.2f}   {np.mean(ok_) if ok_ else 0:9.2f}   {ms:.0f}')
