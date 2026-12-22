import sys; s0=int(sys.argv[1]); ONK=sys.argv[2] if len(sys.argv)>2 else '/dev/shm/kg'
sys.argv=['x','kz',str(s0),'S2']; exec(open('/home/claude/sade/kal/kaskolc.py').read().split("if __name__=='__main__'")[0])
def ham(i,t):
    m=np.memmap(f'{ONK}{i}-S2.raw','u1','r'); b=P*3; j=(s0*L+t) if m.size>=(s0*L+t+1)*b else t; return m[j*b:(j+1)*b].reshape(H,W,3).astype('f4')
def cizgi(d,ek,cz):
    yer=cv2.GaussianBlur(d*ek,(0,0),6)/np.maximum(cv2.GaussianBlur(ek.astype('f4'),(0,0),6),.05); h=cv2.blur(d,(3,3))-yer; return np.sqrt(np.mean(h[cz]**2)),h
if __name__=='__main__':
    Q={k_:[] for k_ in('cikti-girdi','kendi olcumu','oteki gecis','agin girdisi-girdi')}; YER={k_:[] for k_ in Q}
    for t in range(4,14):
        ek,q,ic,di,cz=bolge(t); b=gir(t); pa={'cikti-girdi':(ham(0,t)-b)@LW,'kendi olcumu':((ham(1,t)-127.5)/2)@LW,'oteki gecis':((ham(2,t)-127.5)/2)@LW,'agin girdisi-girdi':(ham(4,t)-b)@LW}
        # karsilastirma: ayni bicim, serit disinda (20 px daha uzakta) = agin/duvarin kendi dalgasi
        kt=(der(t)<.5).astype('u1'); q2=cv2.warpAffine((der(t-1)<.5).astype('u1'),np.float32([[1,0,V+np.sign(V)*22],[0,1,0]]),(W,H),flags=cv2.INTER_NEAREST); uz=(cv2.dilate(q2,k(3))&(1-cv2.erode(q2,k(3)))).astype(bool)&ek
        for n,d in pa.items(): Q[n].append((cizgi(d,ek,cz)[0],int(ham(3,t)[5,5,2]>128))); YER[n].append(cizgi(d,ek,uz)[0])
    print(f'sahne {s0}: ince cizgi rms (8 bit kod)   eski kask siniri | 22 px otesi (olagan dalga) | A olculen kare / B olculen kare')
    for n in Q:
        a=np.array(Q[n]); print(f'  {n:20s} {a[:,0].mean():.2f} | {np.mean(YER[n]):.2f} | {a[a[:,1]==0,0].mean():.2f} / {a[a[:,1]==1,0].mean():.2f}')
