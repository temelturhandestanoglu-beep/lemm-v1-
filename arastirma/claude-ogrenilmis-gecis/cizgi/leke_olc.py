"""leke_olc.py KUME AD=DOSYA.. : Gercek 2 Gecis'e gore genis leke (sigma 4). Sahne basina: butun karelerin ortalamasi / en kotu kare
duvar: figur disi; siluet: figure 48 pikselden yakin; govde: figurun ici. isik = parlaklik lekesi (std), renk = renk lekesi (std), yesil = G-(R+B)/2 fazlaliginin %99,5'i, ayr = ince ayrinti enerjisinin G2'ye orani. 8 bit kod"""
import os,sys,json,numpy as np,cv2
from multiprocessing import get_context
KM=sys.argv[1]; j=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L=j['W'],j['H'],j['L']; n=len(j['ad']); K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(n,L,H,W); m=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(n,L,4,H,W,4); LU=np.float32([.2126,.7152,.0722])
G=np.memmap(f'cik/{KM}-G2.raw' if os.path.exists(f'cik/{KM}-G2.raw') else f'cik/{KM}-G2.raw.yarim','u1','r'); nG=G.size//(L*H*W*3); G=G[:nG*L*H*W*3].reshape(nG,L,H,W,3)
def bul(z,w,s):
    w=w.astype('f4'); a=cv2.GaussianBlur(w,(0,0),s); return cv2.GaussianBlur(z*(w if z.ndim==2 else w[...,None]),(0,0),s)/np.maximum(a if z.ndim==2 else a[...,None],1e-3)
def is_(x):
    a,y,i=x; O=np.memmap(y,'u1','r'); nO=O.size//(L*H*W*3)
    if i>=min(nO,nG): return a,i,None
    O=O[:nO*L*H*W*3].reshape(nO,L,H,W,3); r=[]
    for t in range(2,L):
        b=m[i,t,0,:,:,:3].astype('f4'); v=O[i,t].astype('f4'); g=G[i,t].astype('f4'); f=K[i,t]>0; k=lambda z:np.ones((z,z),'u1'); du=cv2.dilate(f.astype('u1'),k(7))==0; du[:4]=du[-4:]=0; du[:,:4]=du[:,-4:]=0; ya=du&(cv2.dilate(f.astype('u1'),k(97))>0); go=cv2.erode(f.astype('u1'),k(5))>0; q=[]
        for w in(du,ya,go):
            e=bul(v-g,w,4.); l=e@LU; c=e-l[...,None]; z=(e[...,1]-.5*(e[...,0]+e[...,2]))[w]; q+=[float(np.std(l[w])),float(np.sqrt(np.var(c[w],0).mean())),float(np.percentile(z-np.median(z),99.5))]
        hp=lambda z:(z-cv2.blur(z,(5,5)))[du]; ev,eg=hp((v-b)@LU),hp((g-b)@LU); q+=[float(np.sqrt((ev**2).mean()/(eg**2).mean()))]; r.append(q)
    return a,i,np.array(r)
if __name__=='__main__':
    F=[q.split('=') if '=' in q else (q,f'cik/{KM}-{q}.raw') for q in sys.argv[2:]]; F=[(a,y if os.path.exists(y) else y+'.yarim') for a,y in F]; T={}
    with get_context('fork').Pool(2) as p:
        for a,i,r in p.imap_unordered(is_,[(a,y,i) for a,y in F for i in range(n)]): T[a,i]=r
    B=['duvar isik','renk','yesil','siluet isik','renk','yesil','govde isik','renk','yesil','ayr']
    print(f"{'':22s}"+''.join(f'{b:>13s}' for b in B))
    for i in range(n):
        for a,_ in F:
            if T[a,i] is not None: print(f"{j['ad'][i]:9s}{a:13s}"+''.join(f'   {T[a,i][:,k].mean():4.2f}/{T[a,i][:,k].max():5.2f}' if k<9 else f'  {T[a,i][:,k].mean():4.2f}' for k in range(10)))
    if os.environ.get('KARE'):
        k=int(os.environ['KARE'])
        for i in range(n):
            for a,_ in F:
                if T[a,i] is not None: print(j['ad'][i],a,' '.join('%5.2f'%z for z in T[a,i][:,k]))
