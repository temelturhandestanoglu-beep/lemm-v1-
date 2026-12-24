"""bak.py KUME GUC CIKTI [sahne..] : her sahnenin en kotu karesi (V3'un leke+cizgi olcusu), karsitlik 3 kat: V1, V3, Ekstrapolasyon, Gercek 2, Ortak Hizli"""
import sys,json,numpy as np,cv2
KM,g,cik=sys.argv[1:4]; j=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L,n=j['W'],j['H'],j['L'],len(j['ad']); C='/dev/shm/c9/'; S=json.load(open(f'/home/claude/son9/son-{KM}.json')); K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(n,L,H,W)
Y=[('V1',f'{KM}-V1-S{g}'),('V3',f'{KM}-V3-S{g}'),('Ekstra',f'{KM}-E{g}'),('Gercek 2',f'{KM}-G2'),('Ortak',f'{KM}-O-O{g}')]; M={a:np.memmap(C+f+'.raw','u1','r').reshape(n,L,H,W,3) for a,f in Y}; sec=[int(x) for x in sys.argv[4:]] or range(n); sat=[]
for i in sec:
    r=S[f'V3:{g}|{j["ad"][i][2:]}']; p=[(r['leke'][t] or 0)+2*(r['hat'][t] or 0) for t in range(L)]; t=int(np.argmax(p)); du=K[i,t]==0; m0=np.median(M['Gercek 2'][i,t][du],0); q=[]
    ys,xs=np.nonzero(K[i,t]); cx=int(np.clip(xs.mean(),200,W-200)); cy=int(np.clip(ys.min()+90,130,H-130))
    for a,_ in Y:
        im=M[a][i,t].astype('f4'); z=np.clip((im-m0)*3+128,0,255).astype('u1')[cy-130:cy+130,cx-200:cx+200].copy(); cv2.putText(z,f'{j["ad"][i]} k{t} {a}',(6,16),cv2.FONT_HERSHEY_SIMPLEX,.45,(255,255,0),1,cv2.LINE_AA); q.append(z)
    sat.append(np.hstack(q))
cv2.imwrite(cik,np.vstack(sat)[...,::-1],[1,88]); print([(j['ad'][i]) for i in sec],np.vstack(sat).shape)
