"""sinav6_olc.py : altinci sinavin ON-KAYIT-6.md'deki ek sinirlari (dorduncu sinavin sinirlari sinav4_olc.py ile)."""
import json,numpy as np,os
from multiprocessing import get_context
import eskicizgi as e, tarak as t, olcgen as o
Y,P='w8x','p22'; SAH=list(range(10)); K='/home/claude/sade/kayit/'; E2=os.path.exists(K+'i0-E2.raw') and os.path.exists(K+'i9-E2.raw'); kaldi=[]
def sinir(n,ok,d): print(('gecti ' if ok else 'KALDI ')+n+'  '+d); kaldi.extend([] if ok else [n])
def hat(x):
    s,a=x; C=f'/dev/shm/i{s}'; S=o.Sinav(C+'.bin',{a:e.yolu('i',s,a)},C+'.g2'); return x,S.olc(a)[0].get('hat',np.nan)
if __name__=='__main__':
    A=['G2:2',Y+':2',P+':2','s0:2',Y+':3',P+':3','s0:3','E:3']+(['E:2'] if E2 else [])
    with get_context('fork').Pool(2) as p:
        Z={(s,a):r for s,a,n,r in p.map(e.is_,[('i',s,a) for s in SAH for a in A],chunksize=1)}; T={(s,a):r for s,a,n,r in p.map(t.is_,[('i',s,a) for s in SAH for a in(Y+':2',P+':2','s0:2')],chunksize=1)}; H=dict(p.map(hat,[(s,a) for s in SAH for a in A],chunksize=1))
    AD=json.load(open('/dev/shm/i-puan.json')); ad=[AD[f'G2|2|{s}'][0] for s in SAH]; m=lambda a,j:float(np.nanmean([Z[(s,a)][j] for s in SAH])); d3=ad.index('acik-duvar3'); h=lambda a:float(np.nanmean([H[(s,a)] for s in SAH]))
    for g in '23':
        for j in range(3): sinir(f'{g},00 {j+1} kare onceki sinir <= onceki paket ve <= Gercek 2',m(f'{Y}:{g}',j)<=min(m(f'{P}:{g}',j),m('G2:2',j)),f"{m(f'{Y}:{g}',j):.3f} / {m(f'{P}:{g}',j):.3f} / {m('G2:2',j):.3f}  (ilk Sade {m(f's0:{g}',j):.3f}"+(f", Ekstrapolasyon {m(f'E:{g}',j):.3f})" if g=='3' or E2 else ')'))
        if g=='3' or E2: u=lambda a:float(np.nanmean(Z[(d3,a)])); sinir(f'{g},00 acik-duvar3 uc sinir ort <= Ekstrapolasyon',u(f'{Y}:{g}')<=u(f'E:{g}'),f"{u(f'{Y}:{g}'):.3f} / {u(f'E:{g}'):.3f}  (onceki paket {u(f'{P}:{g}'):.3f}, Gercek 2 {u('G2:2'):.3f})")
    q=lambda a,j=0:float(np.nanmean([T[(s,a)][j] for s in SAH])); sinir('2,00 ince hata (tarak) <= onceki paket',q(Y+':2')<=q(P+':2'),f"{q(Y+':2'):.3f} / {q(P+':2'):.3f}  (ilk Sade {q('s0:2'):.3f})")
    sinir('3,00 ortalama kenar izi <= Ekstrapolasyon 3,00',h(Y+':3')<=h('E:3'),f"{h(Y+':3'):.3f} / {h('E:3'):.3f}")
    if E2: print(f"bilgi  2,00 ortalama kenar izi: Sade {h(Y+':2'):.3f}, onceki paket {h(P+':2'):.3f}, Gercek 2 {h('G2:2'):.3f}, Ekstrapolasyon {h('E:2'):.3f}")
    print('== kenar izi sahne sahne: 2,00 ilk/onceki/SIMDI | Gercek 2'+(' | E2' if E2 else '')+'  ||  3,00 ilk/onceki/SIMDI | E3')
    for s in SAH: print(f"   {ad[s]:13s} {H[(s,'s0:2')]:.3f}/{H[(s,P+':2')]:.3f}/{H[(s,Y+':2')]:.3f} | {H[(s,'G2:2')]:.3f}"+(f" | {H[(s,'E:2')]:.3f}" if E2 else '')+f"  ||  {H[(s,'s0:3')]:.3f}/{H[(s,P+':3')]:.3f}/{H[(s,Y+':3')]:.3f} | {H[(s,'E:3')]:.3f}")
    print('KALAN SINIR:',kaldi or 'yok')
