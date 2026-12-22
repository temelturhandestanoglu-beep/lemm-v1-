"""sinav3_olc.py : ucuncu sinavin tek puanlamasi. Y: dondurulmus kural, S: ilk paketteki Sade, N: bir onceki kural (14097c0b), O: Ortak Hizli, G2: Gercek 2 (2,00). Sinirlar ON-KAYIT-3.md'de."""
import sys,json,numpy as np; import olcgen as o
D='/dev/shm/'; Y=lambda a:[f'{D}u3{p}-{a}.raw' for p in 'abc']
S=o.Sinav([D+f'y3{p}.bin' for p in 'abc'],{a+g:Y(a+g) for a in 'YSNO' for g in '23'},[D+'g3a-G2.raw',D+'g3b-G2.raw',D+'g3c-G2.raw'],meta=D+'yeni3.bin')
if __name__=='__main__':
    ad=[a+g for g in '23' for a in 'YNSO']+['G2']; T=o.tablo(S,ad); json.dump(dict(ad=S.AD,olcu=T),open(D+'yeni3-ozet.json','w'),indent=0)
    m=lambda a,q:float(np.mean([r[q] for r in T[a] if q in r])); kaldi=[]
    def sinir(ad_,ok,deger): print(('gecti ' if ok else 'KALDI ')+ad_+'  '+deger); kaldi.extend([] if ok else [ad_])
    for g in '23':
        y,s_,n='Y'+g,'S'+g,g+',00 '
        sinir(n+'cizgi (hat) ort <= Gercek 2',m(y,'hat')<=m('G2','hat'),f"{m(y,'hat'):.3f} / {m('G2','hat'):.3f}  (ilk Sade {m(s_,'hat'):.3f})")
        for i,a in enumerate(S.AD):
            if a in('kask-karsi','acik-duvar'): v,r=T[y][i]['hat'],T['G2'][i]['hat']; sinir(n+a+' duz duvar cizgisi <= max(1,0 ; Gercek 2)',v<=max(1.,r),f"{v:.2f} / {r:.2f}  (ilk Sade {T[s_][i]['hat']:.2f})")
        sinir(n+'baski ort <= ilk Sade',m(y,'baski')<=m(s_,'baski'),f"{m(y,'baski'):.3f} / {m(s_,'baski'):.3f}")
        if g=='2': sinir(n+'Gercek 2 uzakligi ort <= 1,01 x ilk Sade',m(y,'rms')<=1.01*m(s_,'rms'),f"{m(y,'rms'):.3f} / {m(s_,'rms'):.3f}")
        sinir(n+'ayrinti ort >= 0,985 x ilk Sade',m(y,'hf')>=.985*m(s_,'hf'),f"{m(y,'hf'):.3f} / {m(s_,'hf'):.3f}")
        for q,b in(('oyn','oynama'),('tc','tek/cift')):
            sinir(n+b+' ort <= ilk Sade',m(y,q)<=m(s_,q),f"{m(y,q):.3f} / {m(s_,q):.3f}"); k=[S.AD[i] for i in range(S.N) if q in T[y][i] and T[y][i][q]>1.10*T[s_][i][q] and T[y][i][q]-T[s_][i][q]>=.10]; sinir(n+b+' sahne sahne',not k,str(k or 'yok'))
        k=[S.AD[i] for i in range(S.N) if any(abs(T[y][i][c]-T[s_][i][c])>=.5 for c in 'Lab')]; sinir(n+'renk sahne sahne < 0,5',not k,str(k or 'yok'))
        k=[S.AD[i] for i in range(S.N) if T[y][i]['hf']<.95*T[s_][i]['hf']]; sinir(n+'ayrinti sahne sahne >= 0,95',not k,str(k or 'yok'))
        print(f"      bilgi: eski cizgi olcusu Y {m(y,'cizgi'):.3f}  N {m('N'+g,'cizgi'):.3f}  ilk Sade {m(s_,'cizgi'):.3f}  Gercek 2 {m('G2','cizgi'):.3f}")
    print('KALAN SINIR:',kaldi or 'yok')
