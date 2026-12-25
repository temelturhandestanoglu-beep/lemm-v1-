"""ikinci.py CIKTI kume:parca:sahne[,sahne] .. : acilan sahnelerin ikinci kosusu icin set (Ek 6). Kumeyi yeniden cizer (ayni resimler), sahnenin figurlu ve figursuz dizisini alir,
her dizinin 0. karesinde tek pikselin tek kanalini bir kod oynatir. Baska hicbir sey degismez."""
import sys,os,json,subprocess,numpy as np
out=sys.argv[1]; o=[open(out+e,'wb') for e in('','.kat','.temiz')]; T=None
for z in sys.argv[2:]:
    kume,parca,sah=z.split(':'); g='/dev/shm/ikinci-gecici.bin'; subprocess.run(['python3','/home/claude/hayalet/hayalet_veri.py',g,kume],env=dict(os.environ,ESKI='',PARCA=parca),check=True,stdout=subprocess.DEVNULL)
    J=json.load(open(g+'.json')); W,H,L=J['W'],J['H'],J['L']; B=np.memmap(g,'u1','r').reshape(-1,L,4,H*W*4); K=np.memmap(g+'.kat','u1','r').reshape(-1,L,H,W); Z=np.memmap(g+'.temiz','u1','r').reshape(-1,L,H,W,3)
    if T is None: T={k:v for k,v in J.items() if k not in('ad','yol')}; T.update(ad=[],yol={}); assert 'isik' not in J or not J['isik']
    else: assert all(T[k]==J[k] for k in('W','H','L','jit')),'baska titretme'
    for s in sah.split(','):
        for a in(s,s+'-bos'):
            i=J['ad'].index(a); b=np.array(B[i]); p=((H-4)*W+4)*4; v=int(b[0,0,p]); b[0,0,p]=v+1 if v<255 else v-1; o[0].write(b.tobytes()); o[1].write(np.asarray(K[i]).tobytes()); o[2].write(np.asarray(Z[i]).tobytes()); T['ad'].append(a); T['yol'][a]=J['yol'][a]
    del B,K,Z; [os.remove(g+e) for e in('','.kat','.temiz','.json')]
[f.close() for f in o]; json.dump(T,open(out+'.json','w')); print(T['ad'])
