"""kaskolc.py ONEK sahne adlar : acilan duvarda, bir kare onceki kask sinirinda gorunur katkinin (cikti-girdi) sicramasi ve ince cizgisi."""
import sys; A=sys.argv; on,s0,adl=A[1],int(A[2]),A[3].split(',')
sys.argv=['x',str(s0),'a','0',on]; exec(open('/home/claude/sade/kal/kaskbak.py').read().split("if __name__")[0])
V=(45.3,90.7,-60.4)[s0]; LW=np.array([.2126,.7152,.0722],'f4'); k=lambda n:np.ones((n,n),'u1')
def der(t): return np.frombuffer(g[s*L+t,P*12:].tobytes(),'<f4').reshape(H,W)
def bolge(t,kac=1):
    kt=(der(t)<.5).astype('u1'); k1=(der(t-kac)<.5).astype('u1'); q=cv2.warpAffine(k1,np.float32([[1,0,V*kac],[0,1,0]]),(W,H),flags=cv2.INTER_NEAREST); ek=cv2.dilate(kt,k(11))==0
    ek[:, :56]=False; ek[:, -6:]=False                                   # ekran kenari ayri konu
    q3=cv2.dilate(q,k(3))&(1-cv2.erode(q,k(3))); return ek,q,(cv2.erode(q,k(7))>0)&(cv2.erode(q,k(17))==0)&ek,(cv2.dilate(q,k(7))==0)&(cv2.dilate(q,k(17))>0)&ek,(q3>0)&ek
if __name__=='__main__':
    print(f'sahne {s0} (duvar {V} px/kare). 1 kare onceki kask yeri: |ic-dis| = yuzey sicramasi, cizgi = sinirdaki ince cizginin parlakligi (8 bit kod, 3 px), %95 ust')
    for a in adl:
        J=[];C=[];M=[]
        for t in range(4,L):
            c=cik(a,t)
            if c is None: continue
            d=(c-gir(t))@LW; ek,q,ic,di,cz=bolge(t); yer=cv2.GaussianBlur(d*ek,(0,0),6)/np.maximum(cv2.GaussianBlur(ek.astype('f4'),(0,0),6),.05); h=cv2.blur(d,(3,3))-yer
            J.append(np.median(d[ic])-np.median(d[di])); C.append(np.sqrt(np.mean(h[cz]**2))); M.append(np.percentile(np.abs(h[cz]),95))
        if J: print(f'  {a:4s} kare {len(J):2d}  sicrama {np.mean(J):+.2f} (|.| {np.mean(np.abs(J)):.2f})  cizgi rms {np.mean(C):.2f}  %95 {np.mean(M):.2f}')
