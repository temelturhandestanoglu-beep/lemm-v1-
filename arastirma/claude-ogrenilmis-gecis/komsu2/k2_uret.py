"""k2_uret.py : S2 ve nesnesiz esi S2b: Sade ekranindan Komsu ve Komsu 2 (ChatGPT kodu degismeden)."""
import sys; G='/home/claude/sade/komsu2/gpt/arastirma/ikinci-gecis-ogrenci/isik-ayrimi/'; sys.path[:0]=[G+'lab',G+'v2']
import numpy as np,cv2
from gate import detect,track,local_style; from motion import robust; from balanced import refine
cv2.setNumThreads(1); E='/home/claude/iz/egitim/'; H,W=384,640; q8=lambda v:np.rint(np.clip(v,0,1)*255).astype('u1')
z=np.load(E+'S2.npz'); print('S2.npz',z.files,'hareket kayitla ayni',end=' ')
for k in('S2','S2b'):
    b=np.memmap(E+k+'.bin','u1','r',shape=(5,10,4,H,W,4)); s8=np.memmap(E+k+'-oSADE.raw','u1','r',shape=(5,10,H,W,3)); a=open(E+k+'-oK1.raw','wb'); c=open(E+k+'-oK2.raw','wb')
    for i in range(5):
        x=b[i,:,0,...,:3].astype('f4')/255; mv=np.stack([np.ascontiguousarray(b[i,t,2]).view('<f2').reshape(H,W,2).astype('f4') for t in range(10)]); s=s8[i].astype('f4')/255
        if k=='S2': print(bool((mv.astype('f2')==z['mv'][i]).all()),end=' ')
        h1=detect(x,mv); k1=local_style(x,mv,s,track(h1,mv)); h2,fm=robust(x,mv); a2=track(h2,fm); k2=refine(x,fm,s,a2,local_style(x,fm,s,a2)); a.write(q8(k1).tobytes()); c.write(q8(k2).tobytes())
        if k=='S2': print(z['ad'][i],'kamera',[round(float(v),2) for v in mv[1,0,0]],'isaret',int(h1[1:].sum()),int(h2[1:].sum()),flush=True)
