"""dagilim.py CIKTI kume parca sahne n : ayni sahnenin n kopyasi; her kopyada ilk karenin baska bir pikselinde tek kanal bir kod oynar (figurlu ve figursuz ayni yerde). Olcunun kendi dagilimi icin."""
import sys,os,json,subprocess,numpy as np
out,kume,parca,s,n=sys.argv[1:6]; g='/dev/shm/dagilim-gecici.bin'; subprocess.run(['python3','/home/claude/hayalet/hayalet_veri.py',g,kume],env=dict(os.environ,ESKI='',PARCA=parca),check=True,stdout=subprocess.DEVNULL)
J=json.load(open(g+'.json')); W,H,L=J['W'],J['H'],J['L']; B=np.memmap(g,'u1','r').reshape(-1,L,4,H*W*4); K=np.memmap(g+'.kat','u1','r').reshape(-1,L,H,W); Z=np.memmap(g+'.temiz','u1','r').reshape(-1,L,H,W,3)
T={k:v for k,v in J.items() if k not in('ad','yol')}; T.update(ad=[],yol={}); o=[open(out+e,'wb') for e in('','.kat','.temiz')]
for m in range(int(n)):
    for a in(s,s+'-bos'):
        i=J['ad'].index(a); b=np.array(B[i]); p=((H-4-7*m)*W+4+90*m)*4+m%3; v=int(b[0,0,p]); b[0,0,p]=v+1 if v<255 else v-1; ad=a.replace(s,f'{s}.{m+1}'); o[0].write(b.tobytes()); o[1].write(np.asarray(K[i]).tobytes()); o[2].write(np.asarray(Z[i]).tobytes()); T['ad'].append(ad); T['yol'][ad]=J['yol'][a]
del B,K,Z; [os.remove(g+e) for e in('','.kat','.temiz','.json')]; [f.close() for f in o]; json.dump(T,open(out+'.json','w')); print(T['ad'])
