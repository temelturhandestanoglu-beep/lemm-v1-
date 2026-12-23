"""g3ref.py ONEK AD.. : 3,00 ciktilarini gercek uc gecise (G3) gore puanlar (ton, rms, oyn, tc, hf) ve kenar izini G3'unkiyle yazar"""
import sys,os,numpy as np,olcgen as o
on=sys.argv[1]; A=sys.argv[2:]; T={a:[] for a in A+['G2','G3']}; ad=[]
for s in range(10):
    p=f'/home/claude/sade/kayit/{on}{s}-G3.raw'
    if not os.path.exists(p): continue
    C=f'/dev/shm/{on}{s}'; S=o.Sinav(C+'.bin',{**{a:f'/dev/shm/v-{on}{s}-{a}-3.raw' for a in A},'G3':p,'GI':C+'.g2'},p); ad.append(S.AD[0])
    for a in A: T[a].append(S.olc(a)[0])
    T['G3'].append(S.olc('G3')[0]); T['G2'].append(S.olc('GI')[0])
for q in('hat','ton','rms','hf','oyn','tc'):
    print(f'== {q} (referans Gercek 3): '+' '.join(T))
    for i,n in enumerate(ad): print(f'   {n:13s}'+''.join(f"{T[a][i].get(q,np.nan):8.3f}" for a in T))
    print(f"   {'ortalama':13s}"+''.join(f"{np.nanmean([r.get(q,np.nan) for r in T[a]]):8.3f}" for a in T))
