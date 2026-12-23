"""leke.py AD=DOSYA.. : yeni acilan seritte leke ve benek. D = (cikti-oyun) - k*(Gercek 2 - oyun), k her karede seritten uzak duvarda oturtulur.
leke = D'nin 3-14 piksellik bandi, benek = D'nin 1.5 pikselden ince kismi. Seritte (son 4 karede acilan yer) %99 ve rms; yaninda ayni olcu uzak duvarda. 8 bit kod, sahne basina en kotu kare / butun kareler."""
import os,sys,json,numpy as np,cv2
from multiprocessing import get_context
KM=os.environ.get('KUME','cr'); j=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L=j['W'],j['H'],j['L']; n=len(j['ad']); K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(n,L,H,W); m=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(n,L,4,H,W,4); LU=np.float32([.2126,.7152,.0722]); YAS=int(os.environ.get('YAS','4'))
G2=np.memmap(f'cik/{KM}-G2.raw','u1','r').reshape(n,L,H,W,3)
def yas(i,t):
    y=np.full((H,W),99,'i4'); dx=dy=0.
    for k in range(1,min(t,YAS)+1):
        dx+=j['yol'][j['ad'][i]][t-k+1][0]; dy+=j['yol'][j['ad'][i]][t-k+1][1]; M=np.float32([[1,0,dx],[0,1,dy]]); e=cv2.warpAffine((K[i,t-k]>0).astype('u1'),M,(W,H),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderValue=1); y=np.where((e>0)&(y==99),k,y)
    return y
def bul(z,w,s):
    g=lambda q:cv2.GaussianBlur(q,(0,0),s); return g(np.where(w,z,0).astype('f4'))/np.maximum(g(w.astype('f4')),1e-3)
def is_(x):
    a,y,i=x; O=np.memmap(y,'u1','r').reshape(-1,L,H,W,3); r=[]
    for t in range(2,L):
        b=m[i,t,0,:,:,:3].astype('f4'); d=(O[i,t].astype('f4')-b)@LU; g=(G2[i,t].astype('f4')-b)@LU; du=cv2.dilate((K[i,t]>0).astype('u1'),np.ones((7,7),'u1'))==0; du[:4]=du[-4:]=0; du[:,:4]=du[:,-4:]=0; ya=yas(i,t); s=du&(ya<99); u=du&(ya==99)
        if s.sum()<400 or u.sum()<4000: r.append(None); continue
        c=np.polyfit(g[u],d[u],1); D=d-np.polyval(c,g); q=bul(D,du,3)-bul(D,du,14); e=D-bul(D,du,1.5); p=lambda z,w:(np.percentile(np.abs(z[w]),99),float(np.sqrt(np.mean(z[w]**2)))); r.append((*p(q,s),*p(q,u),*p(e,s),*p(e,u)))
    return a,i,r
if __name__=='__main__':
    F=[q.split('=') for q in sys.argv[1:]]; T={}
    with get_context('fork').Pool(2) as p:
        for a,i,r in p.imap_unordered(is_,[(a,y,i) for a,y in F for i in range(n)]): T[a,i]=np.array([z if z else [np.nan]*8 for z in r])
    print(f"{'':10s}"+''.join(f'{x[2:]:>27s}' for x in j['ad'])+'   (leke %99 en kotu, rms/uzak | benek rms/uzak)')
    for a,_ in F: print(f'{a:10s}'+''.join('   %5.2f %4.2f/%4.2f | %4.2f/%4.2f'%(np.nanmax(q[:,0]),*np.sqrt(np.nanmean(q[:,[1,3,5,7]]**2,0))) for q in (T[a,i] for i in range(n))))
    if os.environ.get('KARE'):
        for a,_ in F:
            for i in range(n): print('  ',a,j['ad'][i],' '.join('%4.1f'%z for z in T[a,i][:,0]))
