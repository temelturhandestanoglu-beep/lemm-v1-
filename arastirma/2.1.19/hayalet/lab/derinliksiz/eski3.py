"""eski3.py KUME AD : eski oyun yolu, yalniz 3,00: yayimlanan Sade ile secenek, sinav_h2.py'nin olcusuyle; ayrica iki resmin farki"""
import sys; KM,AD_=sys.argv[1:3]; sys.argv=['x',KM,AD_]; sys.path.insert(0,'/home/claude/hayalet')
import numpy as np, sinav_h2 as s
q='pay bas en tit_y tit_u tit_b gren ton etki ton_b etki_b det fig'.split(); print(' '*13+' '.join(f'{k:>6s}' for k in q))
for i in range(0,s.n,2):
    v,y=[s.is_((a,'3',i))[3] for a in('V3','Y')]
    for n,r in(('V3',v),('yeni',y)): print(f'{s.AD[i]:8s}{n:5s}'+' '.join(f'{r[k]:6.3f}' for k in q))
    A,B=[np.memmap(s.yol(a,'3'),'u1','r').reshape(-1,s.L,s.H,s.W,3) for a in('V3','Y')]
    d=np.abs(A[i].astype('i2')-B[i]).max(-1); d0=np.abs(A[i+1].astype('i2')-B[i+1]).max(-1); f=np.asarray(s.K[i])>0
    print(f"      oran: fig {y['fig']/v['fig']:.3f} det {y['det']/v['det']:.3f} titreme {y['tit_y']/v['tit_y']:.3f} {y['tit_u']/v['tit_u']:.3f} {y['tit_b']/v['tit_b']:.3f} etki {y['etki']/v['etki']:.3f} {y['etki_b']/v['etki_b']:.3f} ton {y['ton']-v['ton']:+.2f}"
          f" | fark: figurde ort {d[f].mean():.3f}, duvarda ort {d[~f].mean():.3f}, >2 kod figur %{100*(d[f]>2).mean():.2f} duvar %{100*(d[~f]>2).mean():.2f}; figursuz resimde >2 kod %{100*(d0>2).mean():.2f}, en cok {d0.max()}")
