"""sinav4_olc.py ONEK [YENI ILK] : dorduncu sinavin sinirlari. skor.py'nin puanlarini (ONEK-puan.json) ve cikti karelerini okur. Sinirlar ON-KAYIT-4.md'de."""
import sys,json,os,numpy as np,olcgen as o
from multiprocessing import get_context
on=sys.argv[1]; Y,S0=(sys.argv[2:4] if len(sys.argv)>3 else ('p20','s0')); D=json.load(open(f'/dev/shm/{on}-puan.json')); sah=sorted({int(k.split('|')[2]) for k in D if k.startswith(Y+'|')})
ad={s:D[f'G2|2|{s}'][0] for s in sah}; r=lambda a,g,s,q:D[f'{a}|{g}|{s}'][1].get(q,np.nan); m=lambda a,g,q:float(np.nanmean([r(a,g,s,q) for s in sah])); kaldi=[]
def ek(s):
    """3,00'un etkisi (|3,00-2,00| parlaklik) ve kontrast (parlakligin standart sapmasi), butun resim"""
    C=f'/dev/shm/{on}{s}'; S=o.Sinav(C+'.bin',{a+g:f'/dev/shm/v-{on}{s}-{a}-{g}.raw' for a in(Y,S0) for g in '23'},C+'.g2'); R={}
    for a in(Y,S0):
        L={g:[S.oku(a+g)(0,t)@o.LU for t in range(3,10)] for g in '23'}; R[a+'etki']=float(np.mean([np.abs(p-q).mean() for p,q in zip(L['3'],L['2'])])); R.update({a+'kont'+g:float(np.mean([p.std() for p in L[g]])) for g in '23'})
    return s,R
def sinir(n,ok,d): print(('gecti ' if ok else 'KALDI ')+n+'  '+d); kaldi.extend([] if ok else [n])
if __name__=='__main__':
    with get_context('fork').Pool(1) as p: E=dict(p.map(ek,sah,chunksize=1))
    e=lambda k:float(np.mean([E[s][k] for s in sah])); u='3,00 '; print('== uc zorunlu olcu')
    sinir(u+'ortalama kenar izi <= Gercek 2',m(Y,'3','hat')<=m('G2','2','hat'),f"{m(Y,'3','hat'):.3f} / {m('G2','2','hat'):.3f}  (ilk Sade {m(S0,'3','hat'):.3f})")
    for s in sah:
        if ad[s].startswith(('acik-duvar','duvar-iki')): sinir(u+ad[s]+' izi <= 1,000',r(Y,'3',s,'hat')<=1.,f"{r(Y,'3',s,'hat'):.3f}  (ilk Sade {r(S0,'3',s,'hat'):.3f}, Gercek 2 {r('G2','2',s,'hat'):.3f})")
        if ad[s].startswith('kask'): sinir(u+ad[s]+' ton farki <= ilk Sade',r(Y,'3',s,'ton')<=r(S0,'3',s,'ton'),f"{r(Y,'3',s,'ton'):.3f} / {r(S0,'3',s,'ton'):.3f}")
    print('== goruntu korunuyor mu'); sinir(u+'etkisi >= ilk Sade',e(Y+'etki')>=e(S0+'etki'),f"{e(Y+'etki'):.3f} / {e(S0+'etki'):.3f}")
    for g in '23':
        n=g+',00 '
        if g=='2': sinir(n+'ortalama kenar izi <= Gercek 2',m(Y,g,'hat')<=m('G2','2','hat'),f"{m(Y,g,'hat'):.3f} / {m('G2','2','hat'):.3f}  (ilk Sade {m(S0,g,'hat'):.3f})"); sinir(n+'Gercek 2 uzakligi <= 1,01 x ilk Sade',m(Y,g,'rms')<=1.01*m(S0,g,'rms'),f"{m(Y,g,'rms'):.3f} / {m(S0,g,'rms'):.3f}")
        sinir(n+'baski ort <= ilk Sade',m(Y,g,'baski')<=m(S0,g,'baski'),f"{m(Y,g,'baski'):.3f} / {m(S0,g,'baski'):.3f}")
        sinir(n+'ayrinti ort >= 0,985 x ilk Sade',m(Y,g,'hf')>=.985*m(S0,g,'hf'),f"{m(Y,g,'hf'):.3f} / {m(S0,g,'hf'):.3f}"); k=[ad[s] for s in sah if r(Y,g,s,'hf')<.95*r(S0,g,s,'hf')]; sinir(n+'ayrinti sahne sahne >= 0,95',not k,str(k or 'yok'))
        for q,b in(('oyn','oynama'),('tc','tek/cift')): sinir(n+b+' ort <= ilk Sade',m(Y,g,q)<=m(S0,g,q),f"{m(Y,g,q):.3f} / {m(S0,g,q):.3f}"); k=[ad[s] for s in sah if r(Y,g,s,q)>1.10*r(S0,g,s,q) and r(Y,g,s,q)-r(S0,g,s,q)>=.10]; sinir(n+b+' sahne sahne',not k,str(k or 'yok'))
        k=[ad[s] for s in sah if any(abs(r(Y,g,s,c)-r(S0,g,s,c))>=.5 for c in 'Lab')]; sinir(n+'renk ve isik sahne sahne < 0,5',not k,str(k or 'yok'))
        k=[E[s][Y+'kont'+g]/E[s][S0+'kont'+g] for s in sah]; sinir(n+'kontrast sahne sahne 0,99-1,01 x ilk Sade',.99<=min(k) and max(k)<=1.01,f'{min(k):.4f} .. {max(k):.4f}')
    print('== kenar izi 3,00, sahne sahne: ilk / yeni / Gercek 2 (2,00)')
    for s in sah: print(f"   {ad[s]:13s} {r(S0,'3',s,'hat'):.3f} / {r(Y,'3',s,'hat'):.3f} / {r('G2','2',s,'hat'):.3f}    ton {r(S0,'3',s,'ton'):.3f} / {r(Y,'3',s,'ton'):.3f}")
    print('KALAN SINIR:',kaldi or 'yok')
