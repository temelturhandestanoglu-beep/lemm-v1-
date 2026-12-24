"""olc.py KUME AD=DOSYA.. : cizgi (sinirdaki piksel iki yandan da parlak, oyunun kendi parlakligi dusulmus), parlama (figurun kenari icinden fazla acilmis), sinirdan uzakta ne degisti"""
import json,sys,os,numpy as np,cv2
KM=sys.argv[1]; j=json.load(open(f'/dev/shm/{KM}.bin.json')); W,H,L,n=j['W'],j['H'],j['L'],len(j['ad']); C='/dev/shm/c9/'
m=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(n,L,4,H,W,4); K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(n,L,H,W); LU=np.float32((.2126,.7152,.0722))
def ac(f):
    f=C+f
    return np.memmap(f,'u1','r').reshape(n,L,H,W,3) if f.endswith('.raw') else np.memmap(f,'<f4','r').reshape(n,L,H,W,3)
Y={q.split('=')[0]:q.split('=')[1] for q in sys.argv[2:]}; g=lambda z,w,s:cv2.GaussianBlur(np.where(w,z,0).astype('f4'),(0,0),s)/np.maximum(cv2.GaussianBlur(w.astype('f4'),(0,0),s),1e-3)
def yuk(O,f,i,t): z=O[i,t].astype('f4'); return z*255 if f.endswith('.f32') else z
if __name__=='__main__':
    R={a:[] for a in Y}
    for a,f in Y.items():
        O=ac(f); A=ac(f.split('@')[1]) if '@' in f else None
        for i in range(n):
            c=[];p=[];e_=[];h_=[]
            for t in range(2,L):
                k=(K[i,t]>0); b=m[i,t,0,:,:,:3].astype('f4')@LU; o=yuk(O,f,i,t)@LU; dw=cv2.distanceTransform((~k).astype('u1'),cv2.DIST_L2,5); df=cv2.distanceTransform(k.astype('u1'),cv2.DIST_L2,5)
                ic=np.zeros((H,W),bool); ic[8:-8,8:-8]=1; wb=(dw>2.5)&(dw<9); fb=(df>2.5)&(df<9); Bg,Bo=g(b,wb,3.),g(o,wb,3.); Fg,Fo=g(b,fb,3.),g(o,fb,3.); ok=ic&(np.abs(Bg-Fg)>30)
                ust=lambda z,B,F:np.maximum(0,z-np.maximum(B,F)); s=ok&(dw<2.4)&(df<2.4); fz=np.maximum(0,ust(o,Bo,Fo)-ust(b,Bg,Fg)); c.append(fz[s])
                e=o-b; s1=ok&(df>.5)&(df<3.4)&(Bg-Fg>30); g8=g(e,(df>7)&(df<13),4.); s1&=df.max()>10; p.append((e-g8)[s1])
                hp=e-cv2.blur(e,(5,5)); u=ic&((dw>5)|(df>5)); h_.append(hp[u]); e_.append(e[u])
            c=np.concatenate(c); p=np.concatenate(p); rms=lambda z:float(np.sqrt(np.mean(np.concatenate(z)**2)))
            R[a].append((c.mean(),np.percentile(c,99),100*(c>6).mean(),p.mean(),rms(e_),rms(h_)))
    print(f"{'':10s}"+''.join(f'{x[2:]:>41s}' for x in j['ad'])+'\n'+f"{'':10s}"+'   cizgi ort  %99  >6 % | parlama | etki ince'*1)
    for a in Y: print(f'{a:10s}'+''.join('   %5.2f %5.1f %5.1f |%5.1f |%5.2f %5.3f'%q for q in R[a])+'   ORT %5.2f %5.1f %5.1f |%5.1f |%5.2f %5.3f'%tuple(np.nanmean(R[a],0)))
