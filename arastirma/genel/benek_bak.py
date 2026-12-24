"""benek_bak.py KUME SAHNE GUC CIKTI [AD] : en buyuk tek piksel sicramalari: oyun | G2 | V3 | E | (H), 8x; kare, yer, deger"""
import os,sys,json,numpy as np,cv2
KM,ad,g,out=sys.argv[1:5]; os.environ['KUME']=KM; sys.argv=['x']; exec(open('/home/claude/renk/leke.py').read().split('def is_(x)')[0].split('"""',2)[2].replace("f'cik/{KM}-G2.raw'","f'/home/claude/genel/veri/{KM}-G2.raw'"))
V='/home/claude/genel/veri/'; C='/dev/shm/c9/'; i=[a[2:] for a in j['ad']].index(ad); k_=lambda z:np.ones((z,z),'u1'); Y={'V3':C+f'{KM}-V3-S{g}.raw','H':C+f'{KM}-H-S{g}.raw','E':V+f'{KM}-E{g}.raw'}; O={a:np.memmap(f,'u1','r').reshape(-1,L,H,W,3) for a,f in Y.items()}; T=[]
for t in range(2,L):
    b=m[i,t,0,:,:,:3].astype('f4'); du=cv2.dilate((K[i,t]>0).astype('u1'),k_(9))==0; du[:4]=du[-4:]=0; du[:,:4]=du[:,-4:]=0; s=du&(yas(i,t)<99); kv=(O['V3'][i,t].astype('f4')-b)@LU; z=np.where(s,np.abs(kv-cv2.medianBlur(kv,3)),0); print('kare',t,'sayi >4: %d >6: %d'%((z>4).sum(),(z>6).sum()),end=' | ')
    for _ in range(2): y,x=np.unravel_index(z.argmax(),z.shape); T.append((float(z[y,x]),t,int(y),int(x))); z[max(0,y-20):y+20,max(0,x-20):x+20]=0
print(); T=sorted(T,reverse=True)[:5]; R=[]
for v,t,y,x in T:
    print('%.1f kare %d (%d,%d) yas %d'%(v,t,x,y,yas(i,t)[y,x])); y0=int(np.clip(y-14,0,H-28)); x0=int(np.clip(x-20,0,W-40)); w=np.s_[y0:y0+28,x0:x0+40]; q=[np.array(m[i,t,0][w][...,:3]),np.array(G2[i,t][w])]+[np.array(O[a][i,t][w]) for a in('V3','H','E')]; R.append(np.hstack([cv2.resize(z,None,fx=9,fy=9,interpolation=0) for z in q]))
cv2.imwrite(out,np.vstack(R)[...,::-1],[1,92])
