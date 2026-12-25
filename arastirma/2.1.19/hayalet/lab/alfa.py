"""alfa.py KUME YOL.. : figurden geriye ne kaldi? Yeni acilan yerde (1-3 kare) figurlu eksi figursuz resim, "bir onceki karede orada duran figur eksi duvar" kalibina izdusurulur.
alfa: figurun duvarla farkinin yuzde kaci duvarda kalmis (isaretli; + = figurun yonunde). Dokunun rastgele farki kalipla iliskisizdir, izdusumde soner."""
import sys,json,numpy as np,cv2
KM=sys.argv[1]; J=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L=J['W'],J['H'],J['L']; AD=J['ad']; LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4')
K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(-1,L,H,W); TZ=np.memmap(f'/dev/shm/{KM}.bin.temiz','u1','r').reshape(-1,L,H,W,3)
tasi=lambda z,vx,vy,b=0:cv2.remap(z,xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=b)
def olc(yol):
    O=np.memmap(yol,'u1','r').reshape(-1,L,H,W,3); s={}
    for i in range(0,len(AD),2):
        yas=np.full((H,W),99,'i2'); kalip=np.zeros((H,W),'f4'); pay=[0.]*4; payda=[0.]*4; en=0.
        for t in range(1,L):
            vx,vy=J['yol'][AD[i]][t]; f0=(K[i,t-1]>0).astype('u1'); f=K[i,t]>0
            geldi=tasi(f0,vx,vy)>0; y=tasi(yas,vx,vy,99); k=tasi(kalip,vx,vy); once=TZ[i,t-1].astype('f4')@LU-TZ[i+1,t-1].astype('f4')@LU; k=np.where(geldi,tasi(once,vx,vy),k)
            yas=np.where(geldi,1,np.where(y<99,y+1,99)).astype('i2'); yas[f]=0; kalip=k
            if t<3: continue
            l=O[i,t].astype('f4')@LU-O[i+1,t].astype('f4')@LU; uz=cv2.dilate(f.astype('u1'),np.ones((5,5),'u1'))==0; uz[:8]=uz[-8:]=0; uz[:,:8]=uz[:,-8:]=0
            for q in(1,2,3):
                m=(yas==q)&uz
                if m.sum()<60: continue
                a=float((l*k)[m].sum()); b=float((k*k)[m].sum()); pay[q]+=a; payda[q]+=b
                if b>0: en=max(en,abs(a/b))
        s[AD[i]]=[100*pay[q]/max(payda[q],1e-9) for q in(1,2,3)]+[100*sum(pay)/max(sum(payda),1e-9),100*en]
    return s
if __name__=='__main__':
    for y in sys.argv[2:]:
        for a,r in olc(y).items(): print(f"{y.split('/')[-1][:-4]:12s} {a:9s} yas1 {r[0]:6.2f}  yas2 {r[1]:6.2f}  yas3 {r[2]:6.2f}  hepsi {r[3]:6.2f}  en zor kare {r[4]:6.2f}  (figur-duvar farkinin %'si)")
