"""zorunlu.py AD.. : uc zorunlu Sade siniri (ucuncu sinavin sahneleri, 3,00): ortalama kenar izi <= 2,836, acik duvar <= 1,000, kaskin arkasindaki ton <= 1,351.
Olcu olcgen.py'nin kendisi (degistirilmedi). Yayimlanan V3'un bilinen degeri 2,570 / 0,217 / 0,952: kosu duzeni dogruysa V3 satiri bunu verir."""
import sys; sys.path[:0]=['/home/claude/iz/dal/arastirma/claude-ogrenilmis-gecis/cizgi']
import numpy as np,olcgen as o
D='/dev/shm/'; AD=sys.argv[1:]
S=o.Sinav(D+'yeni3.bin',{a:f'{D}h/yeni3-{a}-S3.raw' for a in AD},'/home/claude/sade/kayit/yeni3-G2.raw')
T=o.tablo(S,AD,olculer=('hat','baski','ton','rms','hf','dE','oyn','tc'),surec=1,sahne=('hat','ton'))
for a in AD:
    h=float(np.mean([r['hat'] for r in T[a] if 'hat' in r])); d=T[a][S.AD.index('acik-duvar')]['hat']; k=T[a][S.AD.index('kask-karsi')]['ton']
    print(f"{a:6s} kenar izi {h:.3f} (<= 2,836 {'gecti' if h<=2.836 else 'KALDI'})  acik duvar {d:.3f} (<= 1,000 {'gecti' if d<=1. else 'KALDI'})  kask arkasi ton {k:.3f} (<= 1,351 {'gecti' if k<=1.351 else 'KALDI'})")
