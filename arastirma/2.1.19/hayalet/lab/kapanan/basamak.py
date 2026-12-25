"""basamak.py KUME SAHNE GUC AD.. [resim t q] : sinavin kendi basamagi (sinav_h2.basamak), kare kare: ortalama ve 2 kodu gecen pay; istenirse haritasi"""
import sys,numpy as np,cv2; sys.path.insert(0,'/home/claude/hayalet/iz2'); from halka import *
a_=sys.argv[1:]; res=None
if 'resim' in a_: k=a_.index('resim'); res=(int(a_[k+1]),int(a_[k+2])); a_=a_[:k]
km,sah,g,*adlar=a_; J,W,H,L,B,K=yukle(km); i=J['ad'].index(sah); LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4'); gor=lambda z,vx,vy,b=0:cv2.remap(z,xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=b)
def bas(l,ic,dis):
    b=lambda z,q=3.:cv2.GaussianBlur(z.astype('f4'),(0,0),q); wi,wo=b(ic),b(dis); e=(wi>.25)&(wo>.25); I=b(l*ic)/np.maximum(wi,1e-3); O_=b(l*dis)/np.maximum(wo,1e-3); s=np.where(e,I-O_,0); w=b(e,12.); return b(s,12.)/np.maximum(w,1e-3),e,b(np.where(e,I,0),12.)/np.maximum(w,1e-3),b(np.where(e,O_,0),12.)/np.maximum(w,1e-3)
Y=np.full((H,W),99,'i2'); top={a:[] for a in adlar}
O={a:np.memmap(f'/dev/shm/h/{km}-{a}-S{g}.raw','u1','r').reshape(-1,L,H,W,3) for a in adlar}
for t in range(1,L):
    vx,vy=J['yol'][sah][t]; f=gor((K[i,t-1]>0).astype('u1'),vx,vy)>0; y=gor(Y,vx,vy,99); Y=np.where(f,1,np.where(y<99,y+1,99)).astype('i2'); Y[K[i,t]>0]=0
    if t<3: continue
    f5=cv2.dilate((K[i,t]>0).astype('u1'),np.ones((5,5),'u1'))>0; ken=np.zeros((H,W),bool); ken[8:-8,8:-8]=1
    for q in(1,2,3):
        ic,dis=(Y==q)&~f5&ken,(Y>q)&~f5&ken
        if ic.sum()<60: continue
        sat=[]; har=[]
        for a in adlar:
            l=(O[a][i,t].astype('f4')-O[a][i+1,t].astype('f4'))@LU; s,e,I,D=bas(l,ic,dis)
            if e.sum()<20: continue
            top[a]+=[np.abs(s[e])]; sat+=[f"{a}: {np.abs(s[e]).mean():.2f} %{100*(np.abs(s[e])>2).mean():3.0f} (ic {I[e].mean():+6.2f} dis {D[e].mean():+6.2f})"]; har.append((s,e))
        if sat: print(f't{t} yas{q} n={int(e.sum()):5d}  '+'   '.join(sat))
        if res==(t,q):
            C=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3][...,::-1].copy(); im=[C]
            for s,e in har: z=C//3; z[e]=np.stack([np.clip(-s[e]*40,0,255),np.zeros(e.sum()),np.clip(s[e]*40,0,255)],1).astype('u1'); im.append(z)
            cv2.imwrite('/dev/shm/r.png',np.hstack(im))
for a in adlar: z=np.concatenate(top[a]); print(a,f'basamak {z.mean():.2f} pay {100*(z>2).mean():.1f} n={len(z)}')
