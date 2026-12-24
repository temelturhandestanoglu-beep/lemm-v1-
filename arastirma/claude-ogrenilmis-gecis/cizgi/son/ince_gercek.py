"""ince_gercek.py KUME : seritteki ince ayrintinin ne kadari GERCEK (Gercek 2 ile ayni desen), ne kadari hata. pay = Gercek 2 deseninin surumde bulunan kismi (1 = tamami); hata = desen cikinca kalan enerji (kod); uzaklik = Gercek 2'ye rms uzaklik"""
import os,sys,numpy as np,cv2
KM=sys.argv[1]; C='/dev/shm/c9/'; os.environ['KUME']=KM; sys.argv=['x']; exec(open('/home/claude/renk/leke.py').read().split('def is_(x)')[0].split('"""',2)[2].replace("f'cik/{KM}-G2.raw'","f'/dev/shm/c9/{KM}-G2.raw'"))
AD=[a[2:] for a in j['ad']]; k_=lambda z:np.ones((z,z),'u1'); hp=lambda y:y-cv2.blur(y,(5,5))
for g in '23':
    Y={a:np.memmap(C+f'{KM}-{f}.raw','u1','r').reshape(-1,L,H,W,3) for a,f in(('E',f'E{g}'),('O',f'O-O{g}'),('V1',f'V1-S{g}'),('V2',f'V2-S{g}'))}
    print(f'== {g},00   pay / hata / uzaklik'); print(f"{'':9s}"+''.join(f'{a:>22s}' for a in Y)); T={a:[] for a in Y}
    for i in range(n):
        st={a:np.zeros(4) for a in Y}
        for t in range(2,L):
            du=cv2.dilate((K[i,t]>0).astype('u1'),k_(9))==0; du[:4]=du[-4:]=0; du[:,:4]=du[:,-4:]=0; s=du&(yas(i,t)<99)
            if s.sum()<400: continue
            b=m[i,t,0,:,:,:3].astype('f4'); G=hp((G2[i,t].astype('f4')-b)@LU)[s].astype('f8')
            for a,O in Y.items():
                v=hp((O[i,t].astype('f4')-b)@LU)[s].astype('f8'); st[a]+=[(v*G).sum(),(G*G).sum(),(v*v).sum(),len(v)]
        s_=''
        for a,(vg,gg,vv,c) in st.items(): p=vg/gg; h=np.sqrt(max(vv-p*vg,0)/c); u=np.sqrt(max(vv-2*vg+gg,0)/c); T[a].append((p,h,u)); s_+=f'   {p:5.3f} {h:5.3f} {u:5.3f} '
        print(f'{AD[i]:9s}'+s_)
    print(f"{'ORTALAMA':9s}"+''.join('   %5.3f %5.3f %5.3f '%tuple(np.mean(T[a],0)) for a in Y))
