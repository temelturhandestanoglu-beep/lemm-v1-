"""sinav5.py KUME... -- AD,... : Bolgesel sinavi (KURAL.md). Gercek shader ciktilari. Olculer ayri ayri: acilan yerde mutlak fark, ayni uzaklikta hic kapanmamis yerde mutlak fark, ikisinin farki,
eski nesnenin rengine yonelen kisim, gecise gore, sahne sahne, nesnesiz klipte yan etki"""
import numpy as np,cv2,sys
from sinav3 import ref,yas_derinlik,AR,D,H,W,dE; from birles import tasi
f32=np.float32; GOS={'v217':'Ortak Hizli','oSADE':'Sade','oBOLGE':'Bolgesel'}; B_=((1,6),(6,12),(12,24),(24,48)); yy,xx=np.mgrid[:H,:W].astype('f4')
def olc(kum,adl):
    S,E,I,R,P,GC={},{},{},{},{},{}
    for k in kum:
        z=dict(np.load(D+k+'.npz')); ad=[str(a) for a in z['ad']]; b=np.memmap(D+k+'.bin','u1','r',shape=(5,10,4,H,W,4)); bb=np.memmap(D+k+'b.bin','u1','r',shape=(5,10,4,H,W,4)); V={n:[np.memmap(D+f'{q}-{n}.raw','u1','r',shape=(5,10,H,W,3)) for q in(k,k+'b')] for n in adl}
        for i in range(5):
            mv=[m.astype('f4') for m in z['mv'][i]]; Y,var=yas_derinlik(k,i,mv); Ro,Rb=ref(k,i,False,z),ref(k,i,True,z); mvb=[np.ascontiguousarray(bb[i,t,2]).view('<f2').reshape(H,W,2).astype('f4') for t in range(10)]; C=np.zeros((H,W,3),'f4'); on={}
            for t in range(1,10):
                x=np.asarray(b[i,t,0,...,:3],'f4'); w_=lambda a:cv2.remap(a,xx+mv[t][...,0],yy+mv[t][...,1],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE); C=np.where((np.round(Y[t])==1)[...,None],w_(np.asarray(b[i,t-1,0,...,:3],'f4'))-x,w_(C))
                if t<3: continue
                xb=np.asarray(bb[i,t,0,...,:3],'f4'); (p,r),(pb,rb)=Ro(t),Rb(t); ayni=np.abs(x-xb).max(-1)<=1; dep=np.ascontiguousarray(b[i,t,3]).view('<f4').reshape(H,W); nes=dep<.5; uz=cv2.distanceTransform((~nes).astype('u1'),cv2.DIST_L2,5); ac=(Y[t]>=1)&(Y[t]<=9)&ayni; hic=(Y[t]>=90)&~nes&ayni
                Q={GOS.get(n,n):tuple(np.asarray(v[i,t],'f4') for v in V[n]) for n in V}; Q.update({'Gercek 1':(p,pb),'Gercek 2':(r,rb),'Ekstrapolasyon':tuple(255*AR['extrap2'](a/f32(255),c/f32(255)) for a,c in((x,p),(xb,pb)))})
                for n,(v,vb) in Q.items():
                    g=I.setdefault((n,k),np.zeros(2)); g+=[((v-r)**2).sum(),v.size]; g=I.setdefault((n,k+' nesnesiz'),np.zeros(2)); e=vb-rb; g+=[(e*e).sum(),e.size]
                    if n in on: de=e-tasi(on[n],mvb[t])[0]; g=R.setdefault(n,np.zeros(2)); g+=[(de*de).sum(),de.size]
                    on[n]=e
                    if not var: continue
                    v,vb=np.clip(v,0,255).astype('f4'),np.clip(vb,0,255).astype('f4'); e=dE(v,vb); d=v-vb
                    for y in range(1,10):
                        m=(np.round(Y[t])==y)&ayni
                        if m.any(): g=P.setdefault((n,k+ad[i],y,'AB'[t%2]),np.zeros(5)); g+=[m.sum(),(e[m]>=2.3).sum(),np.maximum(e[m]-1,0).sum(),(d[m]*C[m]).sum(),(C[m]**2).sum()]
                    for a,c in B_:
                        u=(uz>=a)&(uz<c)
                        for ad_,m in(('ac',ac&u),('hic',hic&u)):
                            if m.any(): g=S.setdefault((n,k+ad[i],(a,c),ad_),np.zeros(3)); g+=[m.sum(),(e[m]>=2.3).sum(),np.maximum(e[m]-1,0).sum()]
    return S,P,I,R
def yaz(S,P,I,R):
    ns=list(dict.fromkeys(a for a,_,_,_ in S)); sc=sorted({s for _,s,_,_ in S}); ort=[(s,b) for s in sc for b in B_ if all((ns[0],s,b,q) in S and S[ns[0],s,b,q][0]>=400 for q in('ac','hic'))]; sc=[s for s in sc if any(a==s for a,_ in ort)]
    f=lambda n,q,c,s_=None:np.mean([S[n,s,b,q][c]/S[n,s,b,q][0] for s,b in ort if s_ in(None,s)])
    print(f'{len(sc)} nesneli sahne, {len(ort)} sahne-uzaklik dilimi'); print(f"{'':15s}|  YENI ACILAN (mutlak)  | HIC KAPANMAMIS (mutlak) |   FARK (iz)     | eski renge yonelen %  1.kare 2.kare 3-7 | nesnesiz klip oynama")
    for n in ns:
        eb=lambda ys:100*np.mean([sum(P[n,s,y,q][3] for y in ys for q in 'AB' if (n,s,y,q) in P)/max(sum(P[n,s,y,q][4] for y in ys for q in 'AB' if (n,s,y,q) in P),1) for s in sc])
        print(f"{n:15s}| alan %{100*f(n,'ac',1):5.1f} siddet {f(n,'ac',2):5.2f} | alan %{100*f(n,'hic',1):5.1f} siddet {f(n,'hic',2):5.2f} | {100*(f(n,'ac',1)-f(n,'hic',1)):+5.1f}  {f(n,'ac',2)-f(n,'hic',2):+5.2f} | {eb((1,)):21.1f} {eb((2,)):6.1f} {eb(range(3,8)):6.1f} | {np.sqrt(R[n][0]/R[n][1]):.3f}")
    ks=sorted({k for _,k in I}); print("\nGercek 2'ye tam kare rms: "+' | '.join(ks))
    for n in ns: print(f'{n:15s} '+'  '.join(f'{np.sqrt(I[n,k][0]/I[n,k][1]):.3f}' for k in ks))
    print('\nsahne sahne iz siddeti (acilan - hic kapanmamis) ve [acilan mutlak]'); print(' '*15+''.join(f'{s:>16s}' for s in sc))
    for n in ns: print(f'{n:15s}'+''.join(f"{f(n,'ac',2,s)-f(n,'hic',2,s):7.2f} [{f(n,'ac',2,s):5.2f}]" for s in sc))
    print('\nyasa gore acilan yerde mutlak siddet (1..9) ve gecise gore 1-2. kare')
    for n in ns:
        g=lambda ys,qs='AB':np.mean([sum(P[n,s,y,q][2] for y in ys for q in qs if (n,s,y,q) in P)/max(sum(P[n,s,y,q][0] for y in ys for q in qs if (n,s,y,q) in P),1) for s in sc if any((n,s,y,q) in P for y in ys for q in qs)]); print(f'{n:15s}'+' '.join(f'{g((y,)):5.2f}' for y in range(1,10))+f"  | A {g((1,2),'A'):5.2f} B {g((1,2),'B'):5.2f}")
if __name__=='__main__': i=sys.argv.index('--'); yaz(*olc(sys.argv[1:i],sys.argv[i+1].split(',')))
