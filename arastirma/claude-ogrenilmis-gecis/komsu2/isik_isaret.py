"""isik_isaret.py : ani parlama karelerinde (5,6,7) isaretler gercekten yeni acilan yerde mi, yoksa isik yuzunden mi? Iki tespit ayri. Yakin: acilan yere en cok 2 piksel."""
import sys; G='/home/claude/sade/komsu2/gpt/arastirma/ikinci-gecis-ogrenci/isik-ayrimi/'; sys.path[:0]=[G+'lab',G+'v2']
import numpy as np,cv2
from gate import detect; from motion import robust
K='/home/claude/sade/kal/'; W,H,L=640,384,20; D=np.memmap(K+'t.bin','u1','r').reshape(5,L,4,H,W,4); yy,xx=np.mgrid[:H,:W].astype('f4')
for i,ad,ks in((1,'namlu parlamasi',(5,6,7,14,15,16)),(0,'el feneri',tuple(range(1,20))),(2,'genel isik',(3,6,9,12,15,18))):
    x=D[i,:,0,...,:3].astype('f4')/255; mv=np.stack([np.ascontiguousarray(D[i,t,2]).view('<f2').reshape(H,W,2).astype('f4') for t in range(L)]); dep=[np.ascontiguousarray(D[i,t,3]).view('<f4').reshape(H,W) for t in range(L)]; S=np.zeros((2,3)); isik=0
    for q,h in enumerate((detect(x,mv),robust(x,mv)[0])):
        for t in ks:
            on=cv2.remap(dep[t-1],xx+mv[t][...,0],yy+mv[t][...,1],cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=9.); ac=((dep[t]>=.5)&(on<.5)); y=cv2.dilate(ac.astype('u1'),np.ones((5,5),'u1'))>0; nes=cv2.dilate((dep[t]<.5).astype('u1'),np.ones((5,5),'u1'))>0
            S[q]+=[h[t].sum(),(h[t]&y).sum(),(h[t]&~y&~nes).sum()]
            if not q: p=cv2.remap(x[t-1],xx+mv[t][...,0],yy+mv[t][...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); isik+=int((np.abs(x[t]-p).max(-1)>.1).sum())
    print(f'{ad:16s} isigi belirgin degisen piksel {isik:7d} | ilk Komsu isaret {int(S[0,0])}, acilan yerde/yaninda {int(S[0,1])}, nesneden uzak yanlis {int(S[0,2])} | Komsu 2 isaret {int(S[1,0])}, yaninda {int(S[1,1])}, yanlis {int(S[1,2])}')
