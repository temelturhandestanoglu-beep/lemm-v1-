"""leke_bak.py KUME SAHNE GUC CIKTI [kare] : en kotu lekeli kare ve yeri: oyun | G2 | V3 | E | O, altinda D'nin 3-14 piksel bandi x12 ve serit"""
import os,sys,json,numpy as np,cv2
KM,ad,g,out=sys.argv[1:5]; T=int(sys.argv[5]) if len(sys.argv)>5 else None; os.environ['KUME']=KM; sys.argv=['x']; exec(open('/home/claude/renk/leke.py').read().split('def is_(x)')[0].split('"""',2)[2].replace("f'cik/{KM}-G2.raw'","f'/home/claude/genel/veri/{KM}-G2.raw'"))
V='/home/claude/genel/veri/'; C='/dev/shm/c9/'; Y={'V3':C+f'{KM}-V3-S{g}.raw','E':V+f'{KM}-E{g}.raw','O':C+f'{KM}-O-O{g}.raw'}; i=[a[2:] for a in j['ad']].index(ad); k_=lambda z:np.ones((z,z),'u1'); O={a:np.memmap(f,'u1','r').reshape(-1,L,H,W,3) for a,f in Y.items()}
def D_(a,t):
    b=m[i,t,0,:,:,:3].astype('f4'); v=O[a][i,t].astype('f4'); G=G2[i,t].astype('f4'); du=cv2.dilate((K[i,t]>0).astype('u1'),k_(9))==0; du[:4]=du[-4:]=0; du[:,:4]=du[:,-4:]=0; ya=yas(i,t); s=du&(ya<99); u=du&(ya==99); kv,kg=(v-b)@LU,(G-b)@LU
    if s.sum()<400 or u.sum()<4000: return None
    c=np.polyfit(kg[u],kv[u],1); D=kv-np.polyval(c,kg); z=bul(D,du,3)-bul(D,du,14); return z,s,ya,float(np.percentile(np.abs(z[s]),99)),c
R={a:[(lambda q:np.nan if q is None else q[3])(D_(a,t)) for t in range(2,L)] for a in O}
for a in O: print(a,' '.join('%5.2f'%x for x in R[a]))
t=T if T is not None else 2+int(np.nanargmax(R['V3'])); z,s,ya,_,c=D_('V3',t); q=np.where(s,np.abs(z),0); y,x=np.unravel_index(cv2.GaussianBlur(q.astype('f4'),(0,0),4).argmax(),q.shape); print('kare',t,'yer',x,y,'yas',ya[y,x],'deger %.1f'%z[y,x],'dogru',c)
y0=int(np.clip(y-60,0,H-120)); x0=int(np.clip(x-80,0,W-160)); w=np.s_[y0:y0+120,x0:x0+160]; up=lambda p:cv2.resize(p[w],None,fx=3,fy=3,interpolation=cv2.INTER_NEAREST); g0=m[i,t,0,:,:,:3]
S=[up(np.array(g0)),up(np.array(G2[i,t]))]+[up(np.array(O[a][i,t])) for a in O]; B=[up(np.dstack([np.where(s,60,0).astype('u1')]*3)),up(np.dstack([((K[i,t]>0)*120).astype('u1')]*3))]
for a in O: z=D_(a,t)[0]; B.append(up(np.clip(128+z*12,0,255).astype('u1')[...,None].repeat(3,2)))
for p,n_ in zip(S,('oyun','G2',*O)): cv2.putText(p,n_,(6,20),0,.6,(255,255,0),1,cv2.LINE_AA)
cv2.imwrite(out,np.vstack([np.hstack(S),np.hstack(B)])[...,::-1],[1,92])
