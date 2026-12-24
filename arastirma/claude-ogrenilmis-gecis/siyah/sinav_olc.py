"""sinav_olc.py KUME YONTEM KAPALI ESKI YENI : ON-KAYIT-SIYAH.md'nin yedi olcusu"""
import sys,json,numpy as np,cv2
k,y,kap,esk,yen=sys.argv[1:6]
I=json.load(open(f'/dev/shm/{k}.bin.json')); W,H,L,ad=I['W'],I['H'],I['L'],I['ad']
g=np.memmap(f'/dev/shm/{k}.bin','u1','r').reshape(len(ad),L,4,H,W,4)[:,:,0,...,:3].astype('f4'); mv=np.memmap(f'/dev/shm/{k}.bin','<f2','r').reshape(len(ad),L,4,H,W,2)[:,:,2].astype('f4')
Y=np.array([.2126,.7152,.0722],'f4'); oku=lambda m:np.fromfile(f'/dev/shm/c/{k}-{m}-{y}.raw','u1').reshape(len(ad),L,H,W,3).astype('f4')
R={'kapali':oku(kap),'bugun':oku(esk),'yeni':oku(yen)}; k0=R['kapali']; hp=lambda a:a-cv2.GaussianBlur(a,(0,0),3); yy,xx=np.mgrid[0:H,0:W].astype('f4'); top={m:np.zeros(2,int) for m in R}; kot=[]
for i,n in enumerate(ad):
    d={}
    for m,a in R.items():
        c=np.zeros(2,int); tit=[]; once=None
        for t in range(L):
            o=g[i,t]@Y; f=k0[i,t]@Y-a[i,t]@Y
            if t:
                om,fm=cv2.medianBlur(o,5),cv2.medianBlur(f,5)
                for ax in (0,1): s=np.abs(np.diff(fm,axis=ax))[np.abs(np.diff(om,axis=ax))<1]; c+=[(s>=1.9).sum(),(s>=2.9).sum()]
                w=cv2.remap(once,xx+mv[i,t,...,0],yy+mv[i,t,...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); tit.append(np.percentile(np.abs(cv2.GaussianBlur(f-w,(0,0),2)),99.9))
            once=f
        top[m]+=c; t=L-1; o=g[i,t]@Y; z=a[i,t]@Y; b=k0[i,t]@Y; ko=o<8; ge=(o>6)&(o<18); dur=np.abs(g[i,2:]-g[i,2:3]).max((0,-1))<=0
        alt=np.minimum(o,b)-z; usT=(g[i]@Y)>=15.6
        d[m]=dict(b2=c[0],b3=c[1],ust=int(np.any(a[i]!=k0[i],-1)[usT].sum()),alt=100*(alt>1.5).mean(),altb=float(alt.max()),renk=float(np.linalg.norm((a[i,t]-g[i,t])[ko].mean(0))) if ko.sum()>200 else 0.,
                  tit=float((a[i,2:]@Y).std(0)[dur].mean()) if dur.sum()>5000 else -1.,kon=float(np.abs(hp(z))[ge].mean()) if ge.sum()>200 else 0.,oyn=float(max(tit)))
    a,b,c=d['kapali'],d['bugun'],d['yeni']
    print(f"{n:13s} basamak 2+ {b['b2']}->{c['b2']} 3+ {b['b3']}->{c['b3']} | ust {c['ust']} | alt %{c['alt']:.3f} en cok {c['altb']:.1f} | renk {a['renk']:.2f}/{b['renk']:.2f}/{c['renk']:.2f} | titreme {a['tit']:.3f}/{b['tit']:.3f}/{c['tit']:.3f} | kontrast {a['kon']:.2f}/{b['kon']:.2f}/{c['kon']:.2f} | oynama {b['oyn']:.2f}/{c['oyn']:.2f}")
    for ad_,ok in (('3 kod basamak',c['b3']<=20),('ust',c['ust']==0),('alt',c['alt']<=.01 and c['altb']<=2.5),('renk',c['renk']<=b['renk']+.5),('titreme',c['tit']<=max(a['tit'],b['tit'])+.02),('kontrast',c['kon']<=1.12*a['kon'] or a['kon']==0),('oynama',c['oyn']<=b['oyn']+.3)):
        if not ok: kot.append(f'{n}: {ad_}')
print(y,'toplam basamak 2+/3+ bugun',top['bugun'],'yeni',top['yeni'],'| kapi 1:','TUTTU' if top['yeni'][0]<=.1*top['bugun'][0] else 'TUTMADI','| tutmayan:',kot or 'yok')
