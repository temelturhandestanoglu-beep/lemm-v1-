import numpy as np,itertools
S=['g-kar','g-mermer','g-sponza','g-perde','g-gece','g-duz']; T={(s,g):np.load(f'/dev/shm/U-{s}-{g}.npy') for s in S for g in '23'}
ss=lambda a,b,x: (lambda q:q*q*(3-2*q))(np.clip((x-a)/(b-a),0,1))
def olc(w):   # w: ne kadar yeni gecmis (0..1); hata isaretli karisir
    r=[]
    for (s,g),t in T.items(): k=w(t); e=t[:,2]*(1-k)+t[:,3]*k; r.append((np.abs(e).mean()-np.abs(t[:,2]).mean())/np.abs(t[:,2]).mean()*100)
    return np.array(r)
print('sahne sirasi',' '.join(f'{s[2:]}{g}' for s,g in T))
for ad,k in (('genel',5),('genel4',10)):
    for g0,g1 in((1,1.5),(1.25,2),(1.5,2.5),(2,3),(3,4)):
        for f0,f1 in((0,1),(20,35),(30,45),(40,60)):
            r=olc(lambda t:ss(.2,1,t[:,0])*(1-ss(g0,g1,t[:,k]))*ss(f0,f1,t[:,8])); print(f'{ad:6s} {g0}-{g1} fark {f0}-{f1}: en kotu {r.max():+.1f}  '+' '.join(f'{x:+.0f}' for x in r))
