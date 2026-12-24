"""titre.py KUME AD=DOSYA.. : sinir seridinde (3,5 piksel) NR'nin eklediginin kareden kareye oynamasi (figur yerinde duruyor), ve ayni sey icerde"""
import json,sys,numpy as np,cv2
KM=sys.argv[1]; j=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L,n=j['W'],j['H'],j['L'],len(j['ad']); m=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(n,L,4,H,W,4); K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(n,L,H,W); LU=np.float32((.2126,.7152,.0722))
for q in sys.argv[2:]:
    a,f=q.split('='); O=np.memmap('/dev/shm/c9/'+f,'u1','r').reshape(n,L,H,W,3); r=[]
    for i in range(n):
        if 'kosan' in j['ad'][i]: continue
        k=[]; u=[]; eski=None
        for t in range(1,L):
            f_=(K[i,t]>0).astype('u1'); d=np.where(f_>0,cv2.distanceTransform(f_,2,5),cv2.distanceTransform(1-f_,2,5)); e=(O[i,t].astype('f4')-m[i,t,0,:,:,:3])@LU; b=m[i,t,0,:,:,:3].astype('f4')@LU
            if eski is not None and t>2: z=np.abs(e-eski[0]); s=(d<3.5)&(f_==eski[1]); s[:4]=s[-4:]=0; ayni=np.abs(b-eski[2])<12; k.append(z[s&ayni&(f_>0)].mean()); u.append(np.percentile(z[s&ayni&(f_>0)],99))
            eski=(e,f_,b)
        r.append((np.mean(k),np.mean(u)))
    print(f'{a:8s}',' '.join('%5.2f %5.1f'%x for x in r),' ORT %5.2f %5.1f'%tuple(np.mean(r,0)))
