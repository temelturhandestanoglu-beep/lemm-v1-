# halka.py : agsiz. Acilan pikselde kural 'cevrede bu renkte ne var' diye bakinca ne buluyor? (24 halka noktasi, il.comp adim 4'un ayni agirligi)
import json,numpy as np,cv2
kR=[(18,0),(13,13),(0,18),(-13,13),(-18,0),(-13,-13),(0,-18),(13,-13),(28,11),(11,28),(-11,28),(-28,11),(-28,-11),(-11,-28),(11,-28),(28,-11)]
HAL=[(x,y,1.) for x,y in kR]+[(2*x,2*y,.5) for x,y in kR[8:]]
def yukle(km):
    J=json.load(open(f'/dev/shm/{km}.bin.json')); W,H,L=J['W'],J['H'],J['L']; B=np.memmap(f'/dev/shm/{km}.bin','u1','r').reshape(-1,L,4,H*W*4); K=np.memmap(f'/dev/shm/{km}.bin.kat','u1','r').reshape(-1,L,H,W); return J,W,H,L,B,K
if __name__=='__main__':
    for km in ('n2a','n2b'):
        J,W,H,L,B,K=yukle(km); yy,xx=np.mgrid[:H,:W].astype('f4')
        for i in range(0,len(J['ad']),2):
            top=[]; orta=[]; kab=[]
            for t in range(3,L):
                C=np.asarray(B[i,t,0]).reshape(H,W,4)[...,:3].astype('f4')/255; vx,vy=J['yol'][J['ad'][i]][t]; onceki=cv2.remap((K[i,t-1]>0).astype('u1'),xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT)>0
                ac=onceki&(K[i,t]==0); ken=np.zeros((H,W),bool); ken[8:-8,8:-8]=1; ac&=ken; guv=~cv2.dilate(ac.astype('u1'),np.ones((3,3),'u1')).astype(bool)
                y,x=np.nonzero(ac)
                if len(y)<60: continue
                s=np.zeros(len(y))
                for dx,dy,p in HAL:
                    a,b=np.clip(y+dy,0,H-1),np.clip(x+dx,0,W-1); g=C[a,b]-C[y,x]; s+=np.where(guv[a,b],np.exp(-(g*g).sum(1)/.0016)*p,0)
                top.append(s); m=cv2.blur(C.mean(-1),(5,5)); m2=cv2.blur(C.mean(-1)**2,(5,5)); kab.append(np.sqrt(np.maximum(m2-m*m,0))[y,x]*255)
            s=np.concatenate(top); k=np.concatenate(kab); bil=np.clip((s-.2)/1.3,0,1); bil=bil*bil*(3-2*bil)
            print(f"{J['ad'][i]:9s} n={len(s):6d} toplam agirlik %10/25/50/75/90: "+' '.join(f'{q:5.2f}' for q in np.percentile(s,[10,25,50,75,90]))+f"  bilinen ort {bil.mean():.2f}  <0,5: %{100*(bil<.5).mean():.0f}  5x5 oynama (kod) ort {k.mean():.1f}")
