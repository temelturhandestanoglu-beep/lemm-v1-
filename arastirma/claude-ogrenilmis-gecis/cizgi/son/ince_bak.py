"""ince_bak.py KUME SAHNE GUC : 9. sinirda kalan sahnede V1 ile V2'nin ince ayrinti farki nereden geliyor (kare kare, piksel piksel)"""
import os,sys,numpy as np,cv2,warnings
KM,SN,g=sys.argv[1],sys.argv[2],sys.argv[3]; C='/dev/shm/c9/'; os.environ['KUME']=KM; sys.argv=['x']; exec(open('/home/claude/renk/leke.py').read().split('def is_(x)')[0].split('"""',2)[2].replace("f'cik/{KM}-G2.raw'","f'/dev/shm/c9/{KM}-G2.raw'"))
AD=[a[2:] for a in j['ad']]; i=AD.index(SN); k_=lambda z:np.ones((z,z),'u1'); rms=lambda z:float(np.sqrt(np.mean(np.square(z)))) if len(z) else np.nan
Y={a:np.memmap(C+f'{KM}-{f}.raw','u1','r').reshape(-1,L,H,W,3) for a,f in(('G2','G2'),('E',f'E{g}'),('O',f'O-O{g}'),('V1',f'V1-S{g}'),('V2',f'V2-S{g}'))}
hp=lambda y:y-cv2.blur(y,(5,5))
print('kare  alan   ince: G2 E O V1 V2 | V1 enerjisinin en buyuk %1 pikselden gelen payi | o pikseller disinda V1 V2 | V1 ve V2 nin ayrildigi piksel >1')
for t in range(2,L):
    du=cv2.dilate((K[i,t]>0).astype('u1'),k_(9))==0; du[:4]=du[-4:]=0; du[:,:4]=du[:,-4:]=0; ya=yas(i,t); s=du&(ya<99)
    if s.sum()<400: continue
    b=m[i,t,0,:,:,:3].astype('f4'); e={a:hp((O[i,t].astype('f4')-b)@LU) for a,O in Y.items()}
    v1,v2=e['V1'][s],e['V2'][s]; q=np.argsort(-v1**2); bas=q[:max(1,len(q)//100)]; geri=np.ones(len(v1),bool); geri[bas]=0
    print(t,int(s.sum()),' '.join(f'{rms(e[a][s]):.3f}' for a in Y),'|',f'{(v1[bas]**2).sum()/(v1**2).sum():.2f}','|',f'{rms(v1[geri]):.3f} {rms(v2[geri]):.3f}','|',int((np.abs(v1-v2)>1).sum()),'en cok',f'{np.abs(v1-v2).max():.1f}')
    d=np.abs(e['V1']-e['V2'])*s; y,x=np.unravel_index(d.argmax(),d.shape); print('    en buyuk ayrilik',y,x,'yas',ya[y,x],{a:[int(c) for c in O[i,t,y,x]] for a,O in Y.items()},'oyun',[int(c) for c in b[y,x]])
