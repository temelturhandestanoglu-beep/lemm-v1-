"""sinav_h2.py KUME : ON-KAYIT.md'deki sinirlar. V3 bugunku Sade (2.1.18), Y4 gecmisi onarilmis Sade, E Ekstrapolasyon. Gosterilen resimden; figurlu - figursuz eslerle."""
import sys,os,json,numpy as np,cv2
from multiprocessing import get_context
KM=sys.argv[1]; YN=sys.argv[2]; TOPLA=KM=='-'; J=json.load(open(f'/dev/shm/{KM}.bin.json')) if not TOPLA else dict(W=640,H=384,L=12,ad=[]); W,H,L=J['W'],J['H'],J['L']; AD=J['ad']; n=len(AD); LU=np.array([.2126,.7152,.0722],'f4'); k_=lambda z:np.ones((z,z),'u1'); rms=lambda z:float(np.sqrt(np.mean(np.square(z)))); yy,xx=np.mgrid[:H,:W].astype('f4')
if not TOPLA: K=np.memmap(f'/dev/shm/{KM}.bin.kat','u1','r').reshape(-1,L,H,W); TZ=np.memmap(f'/dev/shm/{KM}.bin.temiz','u1','r').reshape(-1,L,H,W,3); B=np.memmap(f'/dev/shm/{KM}.bin','u1','r').reshape(-1,L,4,H*W*4)
yol=lambda a,g:f'/dev/shm/h/{KM}-'+{'V3':f'V3-S{g}','Y':f'{YN}-S{g}','E':f'E-E{g}'}[a]+'.raw'
gorme=lambda z,vx,vy,b=0:cv2.remap(z,xx+vx,yy+vy,cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=b)
def yaslar(i):
    Y=[np.full((H,W),99,'i4')]
    for t in range(1,L):
        vx,vy=J['yol'][AD[i]][t]; f=gorme((K[i,t-1]>0).astype('u1'),vx,vy)>0; y=gorme(Y[-1].astype('i2'),vx,vy,99).astype('i4'); y=np.where(f,1,np.where(y<99,y+1,99)); y[K[i,t]>0]=0; Y.append(y)
    return Y
def basamak(l,ic,dis):   # eski dis cizgide isaretli basamak, cizgi boyunca sigma 12 ile ortalanmis: dokunun rastgele farki soner, kafanin sekli kalir
    b=lambda z,q=3.:cv2.GaussianBlur(z.astype('f4'),(0,0),q); wi,wo=b(ic),b(dis); e=(wi>.25)&(wo>.25); s=np.where(e,b(l*ic)/np.maximum(wi,1e-3)-b(l*dis)/np.maximum(wo,1e-3),0); w=b(e,12.); return np.abs(b(s,12.)/np.maximum(w,1e-3))[e]
hp=lambda z:z-cv2.GaussianBlur(z,(0,0),2.)
def is_(x):
    a,g,i=x; O=np.memmap(yol(a,g),'u1','r').reshape(-1,L,H,W,3); Y=yaslar(i); r={}; ken=np.zeros((H,W),bool); ken[8:-8,8:-8]=1
    cz=[0,0.,0]; en=0.; R=[]; D=[[0.,0.],[0.,0.]]; once=None
    for t in range(L):
        v,v0=O[i,t].astype('f4')@LU,O[i+1,t].astype('f4')@LU; f=K[i,t]>0; f5=cv2.dilate(f.astype('u1'),k_(5))>0; vx,vy=J['yol'][AD[i]][t]; d=cv2.distanceTransform((~f).astype('u1'),cv2.DIST_L2,5); g_,g0=[np.asarray(B[q,t,0]).reshape(H,W,4)[...,:3].astype('f4')@LU for q in(i,i+1)]
        if t>=3:
            l=v-v0
            for q in (1,2,3):
                ic,dis=(Y[t]==q)&~f5&ken,(Y[t]>q)&~f5&ken
                if ic.sum()<60: continue
                s=basamak(l,ic,dis)
                if len(s)>=20: cz[0]+=len(s); cz[1]+=float(s.sum()); cz[2]+=int((s>2).sum()); en=max(en,float(np.percentile(s,99)))
            ya,uz=(d>=4)&(d<40)&ken,(d>=40)&ken; c,c0=[hp(TZ[q,t].astype('f4')@LU) for q in(i,i+1)]; h,h0=hp(v),hp(v0); fi=cv2.erode(f.astype('u1'),k_(7))>0; fi&=ken
            for k,(m,p,q) in enumerate(((ya|uz,h,c),(fi,h,c))): D[k][0]+=float((p*q)[m].sum()); D[k][1]+=float((q*q)[m].sum())
            e=[np.nan]*4
            if once is not None:
                of=cv2.dilate((gorme((K[i,t-1]>0).astype('u1'),vx,vy)),k_(5))>0; ic=np.zeros((H,W),bool); ic[8:-8,max(8,8-vx):W-8-max(vx,0)]=1; z=cv2.blur(v-gorme(once[0],vx,vy),(3,3)); z0=cv2.blur(v0-gorme(once[1],vx,vy),(3,3)); e=[rms(z[ya&~of&ic]),rms(z[uz&~of&ic]),rms(z0[ic]),0.]
            p=cv2.GaussianBlur(v-g_,(0,0),3.); p0=cv2.GaussianBlur(v0-g0,(0,0),3.); R.append(e[:3]+[rms(h[ya]),float((v-g_)[uz].mean()),float(p[uz].std()),float((v0-g0)[ken].mean()),float(p0[ken].std())])
        once=(v,v0)
    m=np.nanmean(R,0); return a,g,i,dict(pay=100*cz[2]/max(cz[0],1),bas=cz[1]/max(cz[0],1),en=en,tit_y=m[0],tit_u=m[1],tit_b=m[2],gren=m[3],ton=m[4],etki=m[5],ton_b=m[6],etki_b=m[7],det=D[0][0]/D[0][1],fig=D[1][0]/D[1][1])
if __name__=='__main__':
    BIR=len(sys.argv)>3 and not TOPLA   # sinav_h2.py KUME AD sonuc.json : yalniz olc ve yaz (parca parca); sinav_h2.py - AD a.json b.json : birlestir ve puanla
    if TOPLA:
        T={}
        for d in sys.argv[3:]:
            for a,g,s,r in json.load(open(d)):
                if s not in AD: AD+=[s,s+'-bos']
                assert (a,g,AD.index(s)) not in T; T[a,g,AD.index(s)]=r
        n=len(AD); YN_=[a for a in('V3','Y','E') if any(q[0]==a for q in T)]; assert len(T)==len(YN_)*2*(n//2),'eksik olcum'
    else:
        YN_=[a for a in('V3','Y','E') if os.path.exists(yol(a,'2'))]
        P=[(a,g,i) for g in '23' for a in YN_ for i in range(0,n,2)]; T={}
        with get_context('fork').Pool(1) as p:
            for a,g,i,r in p.imap_unordered(is_,P): T[a,g,i]=r
    if BIR: json.dump([[a,g,AD[i],r] for (a,g,i),r in T.items()],open(sys.argv[3],'w')); print('olculdu',len(T)); sys.exit()
    S=range(0,n,2); O=lambda a,g,q:float(np.mean([T[a,g,i][q] for i in S])); kal=[]
    for g in '23':
        print(f'== {g},00'); print(f"{'':10s}{'':4s}"+''.join(f'{q:>8s}' for q in T['V3',g,0]))
        for i in S:
            for a in YN_: print(f'{AD[i]:10s}{a:4s}'+''.join(f'{x:8.3f}' for x in T[a,g,i].values()))
        for a in YN_: print(f"{'ORTALAMA':10s}{a:4s}"+''.join(f'{O(a,g,q):8.3f}' for q in T[a,g,0]))
        def s(ad,ok,d=''): print(('gecti ' if ok else 'KALDI ')+g+',00 '+ad+'  '+d); kal.extend([] if ok else [g+',00 '+ad])
        v,y,e=[(lambda a:(lambda q:O(a,g,q)))(a) for a in('V3','Y','E' if 'E' in YN_ else 'V3')]; t=lambda a,i,q:T[a,g,i][q]; k=lambda f:[f'{AD[i]}' for i in S if not f(i)]
        s('1. hayalet: eski kenarin >2 kod payi, ort <= V3/2 ve <= Ekstrapolasyon + 0,2',y('pay')<=v('pay')/2 and y('pay')<=e('pay')+.2,f"{y('pay'):.2f} / {v('pay'):.2f} / {e('pay'):.2f}")
        b=k(lambda i:t('Y',i,'pay')<=t('V3',i,'pay')+.2 and t('Y',i,'bas')<=t('V3',i,'bas')+.05); s('2. hicbir sahnede hayalet artmiyor (pay +0,2, basamak +0,05)',not b,str(b))
        b=k(lambda i:max(t('Y',i,q)/t('V3',i,q) for q in('tit_y','tit_u','tit_b'))<=1.03); s('3. titreme ort <= V3, sahne <= 1,03',y('tit_y')<=v('tit_y') and y('tit_u')<=v('tit_u') and y('tit_b')<=1.01*v('tit_b') and not b,f"{y('tit_y'):.3f}/{v('tit_y'):.3f} {y('tit_u'):.3f}/{v('tit_u'):.3f} {y('tit_b'):.3f}/{v('tit_b'):.3f} {b}")
        b=k(lambda i:t('Y',i,'det')>=.98*t('V3',i,'det') and t('Y',i,'fig')>=.98*t('V3',i,'fig')); s('4. ince ayrinti (duvar, figur) her sahnede >= 0,98 V3',not b,f"{y('det'):.3f}/{v('det'):.3f} {y('fig'):.3f}/{v('fig'):.3f} {b}")
        b=k(lambda i:abs(t('Y',i,'ton')-t('V3',i,'ton'))<=.6 and abs(t('Y',i,'ton_b')-t('V3',i,'ton_b'))<=.15); s('5. ton: figurden uzakta ort fark <= 0,3, sahne <= 0,6; figursuz <= 0,15 kod',not b and np.mean([abs(t('Y',i,'ton')-t('V3',i,'ton')) for i in S])<=.3,str([round(t('Y',i,'ton')-t('V3',i,'ton'),2) for i in S])+str(b))
        b=k(lambda i:all(t('Y',i,q)>=.97*t('V3',i,q) or t('V3',i,q)-t('Y',i,q)<=.1 for q in('etki','etki_b'))); s("6. NR'nin duvardaki etkisi her sahnede   >= 0,97 V3 ya da fark <= 0,1 kod",not b,f"{y('etki'):.3f}/{v('etki'):.3f} {y('etki_b'):.3f}/{v('etki_b'):.3f} {b}")
    print('KALAN SINIR:',kal or 'yok')
