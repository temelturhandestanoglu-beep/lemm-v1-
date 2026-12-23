"""etki.py ONEK AD.. : sahne sahne 3,00'un etkisi ve kontrastin ilk Sade'ye orani (3,00)"""
import sys,json,numpy as np,olcgen as o
from multiprocessing import get_context
on=sys.argv[1]; A=sys.argv[2:]; import glob,os
sah=sorted(int(os.path.basename(x)[len(on):-6]) for x in glob.glob(f'/dev/shm/{on}[0-9]*.kayit'))
def f(s):
    C=f'/dev/shm/{on}{s}'; S=o.Sinav(C+'.bin',{a+g:f'/dev/shm/v-{on}{s}-{a}-{g}.raw' for a in A for g in '23'},C+'.g2'); R={}
    for a in A:
        L={g:[S.oku(a+g)(0,t)@o.LU for t in range(3,10)] for g in '23'}; R[a]=(float(np.mean([np.abs(p-q).mean() for p,q in zip(L['3'],L['2'])])),float(np.mean([p.std() for p in L['3']])))
    return S.AD[0],R
if __name__=='__main__':
    with get_context('fork').Pool(2) as p: T=p.map(f,sah,chunksize=1)
    print(f"{'':14s}"+''.join(f'{a:>16s}' for a in A)+'   (etki / kontrast orani)')
    for n,r in T: print(f'{n:14s}'+''.join(f"{r[a][0]:8.3f} {r[a][1]/r[A[0]][1]:7.4f}" for a in A))
    print(f"{'ortalama':14s}"+''.join(f"{np.mean([r[a][0] for _,r in T]):8.3f} {np.mean([r[a][1]/r[A[0]][1] for _,r in T]):7.4f}" for a in A))
