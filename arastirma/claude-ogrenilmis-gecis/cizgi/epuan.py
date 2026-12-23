"""epuan.py ONEK KURAL : ayni sahnelerde Ekstrapolasyon (E2, E3), Gercek 2, Gercek 3 ve Sade: kenar izi, Gercek 2'ye uzaklik, renk"""
import sys,os,json,numpy as np,olcgen as o
on,Y=sys.argv[1:3]; D=json.load(open(f'/dev/shm/{on}-puan.json')); K='/home/claude/sade/kayit/'; T={}; ad=[]
for s in range(10):
    P={g:f'{K}{on}{s}-{g}.raw' for g in('E2','E3','G3') if os.path.exists(f'{K}{on}{s}-{g}.raw')}
    if len(P)<3: continue
    C=f'/dev/shm/{on}{s}'; S=o.Sinav(C+'.bin',P,C+'.g2'); ad.append(S.AD[0])
    for g in P: T.setdefault(g,[]).append(S.olc(g)[0])
    for n,(a,g) in {'Sade2':(Y,'2'),'Sade3':(Y,'3'),'G2':('G2','2')}.items(): T.setdefault(n,[]).append(D[f'{a}|{g}|{s}'][1])
S2=['Sade2','G2','E2','Sade3','G3','E3']
for q,b in(('hat','kenar izi'),('rms','Gercek 2 (2,00) ile fark'),('dE','renk farki dE'),('oyn','oynama'),('hf','ayrinti')):
    print(f'== {b}: '+'  '.join(S2))
    if q=='hat':
        for i,n in enumerate(ad): print(f'   {n:13s}'+''.join(f"{T[a][i].get(q,np.nan):8.3f}" for a in S2))
    print(f"   {'ortalama':13s}"+''.join(f"{np.nanmean([r.get(q,np.nan) for r in T[a]]):8.3f}" for a in S2))
