"""imza.py KUME YOL.. : figurun BICIMI duvarda kalmis mi? Eski dis cizginin iki yani (yeni acilan yer ile hic ortulmemis duvar), figurlu eksi figursuz resim.
Hem fark hem kalip ("orada duran figur eksi duvar", disarida 0) yakin cevre ortalamasindan arindirilir (sigma 6): figurun yakininda durmasinin duvara yumusak etkisi (o, hayalet degildir) duser;
dokunun rastgele farki kalipla iliskisiz oldugundan izdusumde soner. Sonuc: figurun duvarla farkinin yuzde kaci cizgi boyunca duvarda kalmis."""
import sys,json,numpy as np,cv2
KM=sys.argv[1]; J=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L=J['W'],J['H'],J['L']; AD=J['ad']; LU=np.array([.2126,.7152,.0722],'f4'); yy,xx=np.mgrid[:H,:W].astype('f4')
K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(-1,L,H,W); TZ=np.memmap(f'/dev/shm/{KM}.bin.temiz','u1','r').reshape(-1,L,H,W,3)
tasi=lambda z,vx,vy,b=0:cv2.remap(z,xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=b); G=lambda z,s:cv2.GaussianBlur(z.astype('f4'),(0,0),s)
def olc(yol,SG=6.):
    O=np.memmap(yol,'u1','r').reshape(-1,L,H,W,3); s={}
    for i in range(0,len(AD),2):
        yas=np.full((H,W),99,'i2'); kalip=np.zeros((H,W),'f4'); pay=[0.]*4; payda=[0.]*4; en=[]
        for t in range(1,L):
            vx,vy=J['yol'][AD[i]][t]; f0=(K[i,t-1]>0).astype('u1'); f=K[i,t]>0
            geldi=tasi(f0,vx,vy)>0; y=tasi(yas,vx,vy,99); k=tasi(kalip,vx,vy); once=TZ[i,t-1].astype('f4')@LU-TZ[i+1,t-1].astype('f4')@LU; k=np.where(geldi,tasi(once,vx,vy),k)
            yas=np.where(geldi,1,np.where(y<99,y+1,99)).astype('i2'); yas[f]=0; kalip=k
            if t<3: continue
            l=O[i,t].astype('f4')@LU-O[i+1,t].astype('f4')@LU; uz=cv2.dilate(f.astype('u1'),np.ones((5,5),'u1'))==0; uz[:8]=uz[-8:]=0; uz[:,:8]=uz[:,-8:]=0
            for q in(1,2,3):
                ic=(yas==q)&uz; dis=(yas>q)&uz
                if ic.sum()<60: continue
                m=(ic|dis).astype('f4'); serit=(G(ic,3.)>.1)&(G(dis,3.)>.1)&(ic|dis)
                if serit.sum()<60: continue
                b=np.maximum(G(m,SG),1e-3); hp=lambda z:z-G(z*m,SG)/b
                T,D=hp(np.where(ic,k,0).astype('f4')),hp(l); a=float((D*T)[serit].sum()); c=float((T*T)[serit].sum()); pay[q]+=a; payda[q]+=c; en.append(100*a/c)
        s[AD[i]]=[100*pay[q]/max(payda[q],1e-9) for q in(1,2,3)]+[100*sum(pay)/max(sum(payda),1e-9),max(en,key=abs)]
    return s
if __name__=='__main__':
    for y in sys.argv[2:]:
        for a,r in olc(y).items(): print(f"{y.split('/')[-1][:-4]:12s} {a:9s} yas1 {r[0]:6.2f}  yas2 {r[1]:6.2f}  yas3 {r[2]:6.2f}  hepsi {r[3]:6.2f}  en zor kare {r[4]:6.2f}")
