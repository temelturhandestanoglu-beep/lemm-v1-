"""g3puan.py ONEK : gercek uc gecisin (G3) kenar izi, Sade 3,00 ve Gercek 2 yaninda"""
import sys,os,json,numpy as np,olcgen as o
on=sys.argv[1]; Y=sys.argv[2]; D=json.load(open(f'/dev/shm/{on}-puan.json')); T=[]
print('sahne          Gercek 3 | Gercek 2 | ilk Sade 3,00 | bu kural 3,00')
for s in range(10):
    p=f'/home/claude/sade/kayit/{on}{s}-G3.raw'
    if not os.path.exists(p): continue
    C=f'/dev/shm/{on}{s}'; S=o.Sinav(C+'.bin',{'G3':p},C+'.g2'); r=S.olc('G3')[0]; g=lambda a,k:D[f'{a}|{k}|{s}'][1].get('hat',np.nan)
    T.append((r.get('hat',np.nan),g('G2','2'),g('s0','3'),g(Y,'3'))); print(f'{S.AD[0]:13s}'+''.join(f'{v:11.3f}' for v in T[-1]),'  G3 oyn %.2f tc %.2f hf %.3f'%(r.get('oyn',np.nan),r.get('tc',np.nan),r.get('hf',np.nan)))
print('ortalama     '+''.join(f'{v:11.3f}' for v in np.nanmean(T,0)))
