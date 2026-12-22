"""k2_isik.py : ChatGPT'nin Komsu ve Komsu 2 kurali (degistirilmeden), benim ani isikli dizilerimde. Girdi: gercek buyuk ag + gercek Sade shader'i (t-S2), referans Gercek 2 (t-G2)."""
import sys; G='/home/claude/sade/komsu2/gpt/arastirma/ikinci-gecis-ogrenci/isik-ayrimi/'; sys.path[:0]=[G+'lab',G+'v2']
import numpy as np,cv2,json,time
from gate import detect,track,local_style; from motion import robust; from balanced import refine
cv2.setNumThreads(1); K='/home/claude/sade/kal/'; M=json.load(open(K+'t.bin.json')); W,H,L,n=640,384,M['L'],len(M['ad']); D=np.memmap(K+'t.bin','u1','r').reshape(n,L,4,H,W,4); F=W*H*3
R=lambda k:np.memmap(K+k,'u1','r')[:].reshape(-1,H,W,3); O_,S_,G_=R('t-O2.raw'),R('t-S2.raw'),R('t-G2.raw.yarim'); print('Gercek 2 kare',len(G_))
lab=lambda x:cv2.cvtColor(cv2.blur(np.clip(x,0,1).astype('f4'),(3,3)),cv2.COLOR_RGB2LAB); dE=lambda a,b:np.linalg.norm(lab(a)-lab(b),axis=-1); yy,xx=np.mgrid[:H,:W].astype('f4'); T=[]
for i in range(n):
    x=D[i,:,0,...,:3].astype('f4')/255; mv=np.stack([np.ascontiguousarray(D[i,t,2]).view('<f2').reshape(H,W,2).astype('f4') for t in range(L)]); dep=[np.ascontiguousarray(D[i,t,3]).view('<f4').reshape(H,W) for t in range(L)]
    s=S_[i*L:(i+1)*L].astype('f4')/255; o=O_[i*L:(i+1)*L].astype('f4')/255; t0=time.time()
    h1=detect(x,mv); a1=track(h1,mv); k1=local_style(x,mv,s,a1); h2,fm=robust(x,mv); a2=track(h2,fm); k2=refine(x,fm,s,a2,local_style(x,fm,s,a2)); sure=time.time()-t0
    yas=np.full((H,W),99.,'f4'); Y=[yas]
    for t in range(1,L):
        mx,my=xx+mv[t][...,0],yy+mv[t][...,1]; on=cv2.remap(dep[t-1],mx,my,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=9.); ya=cv2.remap(yas,mx,my,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=99); yas=np.where(dep[t]<.5,99,np.where(on<.5,1,np.minimum(ya+1,99))).astype('f4'); Y.append(yas)
    ac=np.stack(Y)==1; ge=np.stack(Y)<=2; ev=[t for a,t in M['olay'] if a==i]; ks=mv[1:,0,0]
    r=dict(ad=M['ad'][i],isik=(M['isik']*n)[i],kamera=[round(float(v),2) for v in mv[1,0,0]],nesne=round(float(np.mean([(d<.5).mean() for d in dep])),3),acilan=int(ac.sum()))
    for nm,h in(('K1',h1),('K2',h2)): r[nm+' isaret']=int(h[1:].sum()); r[nm+' dogru%']=round(100*float((h&ac)[1:].sum()/max(h[1:].sum(),1)),1); r[nm+' yakalama%']=round(100*float((h&ac)[1:].sum()/max(ac[1:].sum(),1)),1)
    son=min(L,len(G_)-i*L); E={k:[] for k in 'O S K1 K2'.split()}; A={k:[] for k in E}
    for t in range(2,max(son,2)):
        g=G_[i*L+t].astype('f4')/255
        for k,v in(('O',o),('S',s),('K1',k1),('K2',k2)):
            E[k].append(255**2*float(((v[t]-g)**2).mean())); d=dE(v[t],g); m=ge[t]
            if m.sum()>30: A[k].append((float(d[m].sum()),int(m.sum())))
    r['tam kare rms']={k:round(float(np.sqrt(np.mean(v))),3) for k,v in E.items()}; r['acilan 1-2 dE']={k:round(sum(a for a,_ in v)/max(sum(b for _,b in v),1),3) for k,v in A.items()}
    r['Sade ile farkli piksel %']={k:round(100*float((np.abs(v-s).max(-1)>.5/255).mean()),3) for k,v in(('K1',k1),('K2',k2))}; r['sn']=round(sure,1)
    print(json.dumps(r,ensure_ascii=False),flush=True)
    if i==1: np.savez('/home/claude/sade/komsu2/ben/parlama.npz',k2=(k2[4:9]*255).round().astype('u1'),k1=(k1[4:9]*255).round().astype('u1'),h2=h2[4:9],a2=a2[4:9]); print('parlama kareleri: Komsu 2 ile Sade arasinda degisen piksel',[int((np.abs(k2[t]-s[t]).max(-1)>.5/255).sum()) for t in range(4,9)],'isaret',[int(h2[t].sum()) for t in range(4,9)],'ilk Komsu isaret',[int(h1[t].sum()) for t in range(4,9)],'gercek acilan',[int(ac[t].sum()) for t in range(4,9)])
