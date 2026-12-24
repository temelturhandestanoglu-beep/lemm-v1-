"""sinav3_degisen.py KUME BUGUN YENI : oyunda 6 kod ve ustu, 2 koddan cok degisen pikseller (ve parlayanlar): iki gercek gecise uzaklik"""
import json,sys,numpy as np
k,e,n_=sys.argv[1:4]; Y=np.array([.2126,.7152,.0722],'f4'); I=json.load(open(f'/dev/shm/{k}.bin.json')); W,H,L,A=I['W'],I['H'],I['L'],I['ad']; G=np.memmap(f'/dev/shm/{k}.bin','u1','r').reshape(len(A),L,4,H,W,4)[:,:,0,...,:3].astype('f4'); o=lambda p:np.fromfile(p,'u1').reshape(len(A),L,H,W,3).astype('f4')
g2=o(f'/dev/shm/c/{k}-k0-G2.raw')
for i,n in enumerate(A):
    for y in ('E2','E3'):
        a,b=[o(f'/dev/shm/c/{k}e-{m}-{y}.raw')[i] for m in (e,n_)]; d=np.abs(b-a).max(-1); mx=G[i].max(-1); u=(b-a)@Y
        for ad,s in (('6+ kodda >2 degisen',(d>2)&(mx>=6)),('>1 kod parlayan',u>1)):
            if s.sum()>50: print(f'{n:15s} {y} {ad}: %{100*s.mean():.2f} piksel | oyun {(G[i]@Y)[s].mean():.1f} bugun {(a@Y)[s].mean():.1f} yeni {(b@Y)[s].mean():.1f} Gercek 2 {(g2[i]@Y)[s].mean():.1f} | uzaklik {np.abs(a-g2[i]).mean(-1)[s].mean():.2f} -> {np.abs(b-g2[i]).mean(-1)[s].mean():.2f}')
