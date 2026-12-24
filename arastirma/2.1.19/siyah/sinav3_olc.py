"""sinav3_olc.py KUME BUGUN YENI [BUGUN_OTO YENI_OTO] : ON-KAYIT-EKSTRAPOLASYON-SIYAH.md'nin yedi olcusu. Resimler /dev/shm/c/KUMEe-AD-E2|E3.raw, iki gercek gecis /dev/shm/c/KUME-k0-G2.raw"""
import sys,json,numpy as np,cv2
k,esk,yen=sys.argv[1:4]; oto=sys.argv[4:6]
I=json.load(open(f'/dev/shm/{k}.bin.json')); W,H,L,A=I['W'],I['H'],I['L'],I['ad']; Y=np.array([.2126,.7152,.0722],'f4')
G=np.memmap(f'/dev/shm/{k}.bin','u1','r').reshape(len(A),L,4,H,W,4)[:,:,0,...,:3].astype('f4'); oku=lambda p:np.fromfile(p,'u1').reshape(len(A),L,H,W,3).astype('f4')
R={(m,y):oku(f'/dev/shm/c/{k}e-{m}-{y}.raw') for m in (esk,yen,*oto) for y in ('E2','E3')}; g2=oku(f'/dev/shm/c/{k}-k0-G2.raw'); kot=[]; uz=np.zeros((2,2))
def sinir(i,a):
    s=n=0
    for t in range(L):
        mx=G[i,t].max(-1); z=a[i,t]@Y
        for ax in (0,1):
            p=(mx[:-1],mx[1:],z[:-1],z[1:]) if ax==0 else (mx[:,:-1],mx[:,1:],z[:,:-1],z[:,1:])
            for u,v,zu,zv in (p,(p[1],p[0],p[3],p[2])): w=(u==0)&(v>=1)&(v<=2); s+=float((zv-zu)[w].sum()); n+=int(w.sum())
    return (s/n if n else 0.),n
def basamak(a):
    c=[]
    for i in range(len(A)):
        q=0
        for t in range(L):
            o,z=cv2.medianBlur(G[i,t]@Y,5),cv2.medianBlur(a[i,t]@Y,5)
            for ax in (0,1): q+=int(((np.abs(np.diff(z,axis=ax))>=2.9)&(np.abs(np.diff(o,axis=ax))<1)).sum())
        c.append(q)
    return np.array(c)
for i,n in enumerate(A):
    mx=G[i].max(-1); ko=mx<=2; d=[np.abs(R[m,'E2'][i]-g2[i]).mean(-1) for m in (esk,yen)]; s=''
    if ko.sum()>200:
        u=[float(v[ko].mean()) for v in d]; uz+=[[v[ko].sum(),ko.sum()] for v in d]; s=f'0-2 kod Gercek 2ye uzaklik {u[0]:.2f}->{u[1]:.2f}'; 
        if u[1]>u[0]+.3: kot.append(f'{n}: 2 uzaklik')
    a,b=R[esk,'E3'][i],R[yen,'E3'][i]; ust=mx>=6; dy=(b-a)@Y; f=np.abs(b-a).max(-1)
    (s0,n0),(s1,_)=sinir(i,R[esk,'E3']),sinir(i,R[yen,'E3']); (sg,_)=sinir(i,g2)
    dur=np.abs(G[i,1:]-G[i,1:2]).max((0,-1))<=0; tit=[float((v[1:]@Y).std(0)[dur].mean()) if dur.sum()>5000 else -1. for v in (a,b)]
    print(f'{n:15s} {s} | siyah sinirinda adim bugun {s0:+.2f} yeni {s1:+.2f} (Gercek 2 {sg:+.2f}, {n0} cift) | 6+ kod: ort {f[ust].mean():.3f} p99,9 {np.percentile(f[ust],99.9):.1f} | parlayan p99,99 {np.percentile(dy,99.99):.2f} | titreme {tit[0]:.3f}->{tit[1]:.3f} | degisen %{100*(f>0).mean():.1f}')
    if n0>200 and s1<-.5: kot.append(f'{n}: 3 sinir')
    if f[ust].mean()>.5 or np.percentile(f[ust],99.9)>4: kot.append(f'{n}: 4 ust')
    if np.percentile(dy,99.99)>1.5: kot.append(f'{n}: 5 parlama')
    if tit[1]>tit[0]+.02: kot.append(f'{n}: 6 titreme')
    if n=='lamba' and f.max()>0: kot.append(f'{n}: 1 denetim')
u=uz[:,0]/uz[:,1]; print('0-2 kod toplam uzaklik %.2f -> %.2f (%%%.0f az)'%(u[0],u[1],100*(1-u[1]/u[0])))
if u[1]>.75*u[0]: kot.append('2 toplam')
print('basamak 3+ (E3), siyah ayari kapali: bugun',basamak(R[esk,'E3']),'yeni',basamak(R[yen,'E3']))
if oto:
    p,q=basamak(R[oto[0],'E3']),basamak(R[oto[1],'E3']); print('basamak 3+ (E3), siyah Otomatik: bugun',p,p.sum(),'yeni',q,q.sum())
    if q.sum()>p.sum(): kot.append('7 basamak')
print('tutmayan:',kot or 'yok')
