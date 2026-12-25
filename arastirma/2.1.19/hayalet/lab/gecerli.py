"""gecerli.py a.json b.json : h4 gecerli mi (ON-KAYIT, Ek 2)? Yalniz dayanaklar okunur. Cikis 0: gecerli."""
import json,sys,numpy as np
T={}
for d in sys.argv[1:]:
    for a,g,s,r in json.load(open(d)): T[a,g,s]=r
assert {k[0] for k in T}=={'V3','E'}; S=sorted({k[2] for k in T}); assert len(S)==6; ok=True
for g in '23':
    for s in S: print(g,f'{s:10s}',' '.join(f"{a}: pay {T[a,g,s]['pay']:5.2f} bas {T[a,g,s]['bas']:.3f} en {T[a,g,s]['en']:.2f}  " for a in('V3','E')))
    v,e=[float(np.mean([T[a,g,s]['pay'] for s in S])) for a in('V3','E')]; k=v>=1 and e<=v/2; ok&=k; print(g,f'ORTALAMA pay: Sade {v:.2f} (en az 1), Ekstrapolasyon {e:.2f} (en cok {v/2:.2f}) ->','gecerli' if k else 'GECERSIZ')
sys.exit(0 if ok else 1)
