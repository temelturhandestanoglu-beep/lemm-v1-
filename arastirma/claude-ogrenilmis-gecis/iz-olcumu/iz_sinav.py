"""iz_sinav.py : sinav dizilerinin nesneli (S0) ve nesnesiz (S0b) esleriyle iz. Olcu bench/kabul.py ile ayni.
X = (V_nesneli - V_nesnesiz) - (R_nesneli - R_nesnesiz), nesnenin son 1-7 karede actigi yuzeyde. Oz iz = yontemin kendi (V_nesneli - V_nesnesiz) farki."""
import numpy as np,cv2,sys,os
sys.path.insert(0,'/home/claude/iz/gpt/arastirma/ikinci-gecis-ogrenci'); sys.path.insert(0,'/home/claude/iz/bench')
from score import silver_arms
A=silver_arms(); D='/home/claude/iz/egitim/'; H,W=384,640; k=sys.argv[1] if len(sys.argv)>1 else 'S0'
lab=lambda x:cv2.cvtColor((cv2.blur(np.clip(x,0,255),(3,3))/255).astype(np.float32),cv2.COLOR_RGB2LAB); dE=lambda a,b:np.linalg.norm(lab(a)-lab(b),axis=-1)
z=np.load(D+k+'.npz'); y1,y2,zm,zx=z['y1'],z['y2'],z['mv'],z['x']; ad=[str(a) for a in z['ad']]; g=np.memmap(D+k+'b.g2.gecis','<u2','r',shape=(5,7,2,H,W,3)); b=np.memmap(D+k+'.bin','u1','r',shape=(5,10,4,H,W,4)); bb=np.memmap(D+k+'b.bin','u1','r',shape=(5,10,4,H,W,4))
ortak=sorted({f[len(k)+1:-4] for f in os.listdir(D) if f.startswith(k+'-') and f.endswith('.raw')}&{f[len(k)+2:-4] for f in os.listdir(D) if f.startswith(k+'b-') and f.endswith('.raw')}); V={n:[np.memmap(D+f'{q}-{n}.raw','u1','r',shape=(5,10,H,W,3)) for q in(k,k+'b')] for n in ortak}; S={}
for i in range(5):
    yas=np.full((H,W),99.,'f4'); yy,xx=np.mgrid[:H,:W].astype('f4'); mv=zm[i].astype('f4'); dep=[np.ascontiguousarray(b[i,t,3]).view('<f4').reshape(H,W) for t in range(10)]
    if min(float((d<.5).mean()) for d in dep[3:])==0: print(ad[i],'nesne yok, atlandi'); continue
    for t in range(1,10):
        mx,my=xx+mv[t][...,0],yy+mv[t][...,1]; o=cv2.remap(dep[t-1],mx,my,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=9.); ya=cv2.remap(yas,mx,my,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=99); yas=np.where(dep[t]<.5,99,np.where(o<.5,1,np.minimum(ya+1,99))).astype('f4')
        if t<3: continue
        ayni=np.abs(zx[i,t].astype('f4')-bb[i,t,0,...,:3]).max(-1)<=1   # iki este de ayni girdi
        m=(yas>=1)&(yas<=7)&ayni
        if m.sum()<30: continue
        x,xb=zx[i,t].astype('f4'),np.asarray(bb[i,t,0,...,:3],'f4'); p,pb=np.clip(y1[i,t-3].astype('f4')/8,0,255),np.asarray(g[i,t-3,0],'f4')/257; r,rb=y2[i,t-3].astype('f4')/8,np.asarray(g[i,t-3,1],'f4')/257; Q={'Gercek 2':(r,rb),'Gercek 1':(p,pb)}
        for n,q in(('Ekstrapolasyon','extrap2'),('GPT 57','adaptive')): Q[n]=tuple(255*A[q](a/np.float32(255),c/np.float32(255)) for a,c in((x,p),(xb,pb)))
        for n,v in V.items(): Q[n]=(np.asarray(v[0][i,t],'f4'),np.asarray(v[1][i,t],'f4'))
        for n,(v,vb) in Q.items(): X=(v-vb)-(r-rb); e=dE(np.clip(vb+X,0,255),vb)[m]; oz=dE(v,vb)[m]; S.setdefault((n,ad[i]),[]).append((m.sum(),(e>=2.3).sum(),np.maximum(e-1,0).sum(),(oz>=2.3).sum(),np.maximum(oz-1,0).sum()))
u=list(dict.fromkeys(a for _,a in S)); T={n:{a:np.sum(S[n,a],0) for a in u} for n in dict.fromkeys(n for n,_ in S)}
print('piksel-kare',{a:int(T['Gercek 2'][a][0]) for a in u}); print(f"{'':16s}| gorunur iz alani % (Gercek 2'den fazla)"+' '*8+'| siddet'+' '*34+'| OZ iz alani %, siddet'); print(f"{'':16s}| "+''.join(f'{a[:9]:>10s}' for a in u)+'   esit agirlik | '+''.join(f'{a[:9]:>10s}' for a in u)+'   esit agirlik |')
o0=None
for n in T:
    al=[100*T[n][a][1]/T[n][a][0] for a in u]; en=[T[n][a][2]/T[n][a][0] for a in u]; oa=[100*T[n][a][3]/T[n][a][0] for a in u]; oe=[T[n][a][4]/T[n][a][0] for a in u]
    if n=='v217': o0=(np.mean(al),np.mean(en))
    print(f'{n:16s}| '+''.join(f'{v:10.2f}' for v in al)+f'{np.mean(al):10.2f}      | '+''.join(f'{v:10.3f}' for v in en)+f'{np.mean(en):10.3f}      | {np.mean(oa):6.2f} {np.mean(oe):.3f}')
if o0:
    for n in T: print(f"{n:16s} Ortak Hizliya gore: alan {100*(1-np.mean([100*T[n][a][1]/T[n][a][0] for a in u])/o0[0]):+.0f}%  siddet {100*(1-np.mean([T[n][a][2]/T[n][a][0] for a in u])/o0[1]):+.0f}%")
