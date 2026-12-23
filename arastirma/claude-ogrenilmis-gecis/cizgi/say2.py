import sys,json,numpy as np
g,b=sys.argv[1:3]; j=json.load(open(b+'.json')); L=j['L']; m=np.memmap(g,'<f2','r').reshape(len(j['ad']),L+1,int(__import__('os').environ.get('H',384)),640,4)
for i,a in enumerate(j['ad']):
    r=[int((m[i,t+1,:,:,0]>0).sum()) for t in range(1,L)]; print(f"{a:16s} {'SIFIR' if sum(r)==0 else 'DOKUNUR '+' '.join(map(str,r))}",flush=True)
