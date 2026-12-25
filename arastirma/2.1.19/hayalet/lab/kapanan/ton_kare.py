"""ton_kare.py AD.. : zorunlu ucuncu sinirin (kaskin arkasindaki ton) kare kare degeri ve isaretli ortalamasi; olcgen.py'nin ayni hesabi"""
import sys; sys.path[:0]=['/home/claude/iz/dal/arastirma/claude-ogrenilmis-gecis/cizgi']
import numpy as np,cv2,olcgen as o
AD=sys.argv[1:]; D='/dev/shm/'; S=o.Sinav(D+'yeni3.bin',{a:f'{D}h/yeni3-{a}-S3.raw' for a in AD},'/home/claude/sade/kayit/yeni3-G2.raw'); LU=o.LU; G=S.oku('G2'); i=S.AD.index('kask-karsi')
for a in AD:
    V=S.oku(a)
    for t in range(2,S.L):
        mv,ic,ek,band,hal,uz,x,q=S.geo(i,t)
        if t<3 or band.sum()<=300 or hal.sum()<=150 or uz.sum()<=150: print(a,t,'olculmez',int(band.sum())); continue
        m=ek.astype('f4'); bl=lambda z:cv2.GaussianBlur((z@LU)*m,(0,0),4.)/np.maximum(cv2.GaussianBlur(m,(0,0),4.),.04); e=bl(V(i,t)-G(i,t)); g=S.gir(i,t); n=bl(V(i,t)-g); r=bl(G(i,t)-g); md=np.median(e[uz])
        print(f"{a:5s} t{t} hiz {int(S.mvv(i,t)[...,0].max()):3d} band {int(band.sum()):5d}  ton {((e[band]-md)**2).mean()**.5:6.2f}  ort {(e[band]-md).mean():+6.2f} | NR etkisi bandda {n[band].mean():+6.2f} uzakta {np.median(n[uz]):+6.2f} | iki gercek gecis {r[band].mean():+6.2f} / {np.median(r[uz]):+6.2f}")
