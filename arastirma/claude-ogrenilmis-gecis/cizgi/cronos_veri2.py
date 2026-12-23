"""cronos_veri2.py CIKTI : Cronos yolunun ikinci seti. Birinciden farki: (1) kamera karede 45-70 piksel doner (oyunda 60 FPS'te hizli donusun piksel karsiligi), (2) hareket vektoru UE'nin verdigi gibi GENISLETILMIS: her piksel 3x3 komsulugunda en yakin nesnenin vektorunu tasir. Titretme, gren, yumusatmasiz ornekleme ayni."""
import sys
src=open('/home/claude/renk/cronos_veri.py').read(); ns=src[src.index('import sys'):src.index("B={'c-duz'")].replace("TUM=['c-duz','c-doku','c-acik','c-koridor','c-fener']","TUM=['d-duz','d-acik','d-fener','d-doku']").replace('default_rng(2077)','default_rng(90210)').replace('GW,GH=W3+2400,H3+400','GW,GH=W3+4200,H3+500'); exec(ns)
leke=cv2.resize(rg.normal(0,1,(9,50)).astype('f4'),(GW,GH),interpolation=cv2.INTER_CUBIC)
B={'d-duz':duvar(88,(.96,1.,1.04),8,1.1,.5),'d-acik':duvar(172,(1.,1.01,.97),7,.7,.7),'d-fener':duvar(112,(1.03,.99,.9),14,2.6,1.2),'d-doku':buyuk('gi_yansima',4200)}
FIG={'d-duz':buyuk('motosiklet',2600)*.6,'d-acik':buyuk('helmet',2600)*.5,'d-fener':buyuk('scooter',2600)*.5,'d-doku':buyuk('motor',2600)*.55}
YOL={'d-duz':[(0,0),(20,0),(45,1),(62,1),(70,0),(66,-1),(50,-1),(30,0),(8,0),(-22,0),(-48,1),(-63,1)],'d-acik':[(0,0),(-18,0),(-40,-1),(-58,-2),(-68,0),(-70,1),(-61,2),(-42,1),(-20,0),(5,0),(34,-1),(57,-1)],'d-fener':[(0,0),(16,0),(38,0),(55,1),(64,2),(60,1),(47,0),(28,-1),(12,-1),(-15,0),(-41,0),(-59,1)],'d-doku':[(0,0),(-14,0),(-33,1),(-47,1),(-54,0),(-50,-1),(-37,-1),(-22,0),(-8,0),(14,0),(35,1),(49,1)]}
o=open(out,'wb'); K=open(out+'.kat','wb')
def genislet(mv,dep):   # en yakin (kucuk derinlik) komsunun vektoru
    e=dep.copy(); r=mv.copy()
    for j in(-1,0,1):
        for i in(-1,0,1):
            M=np.float32([[1,0,i],[0,1,j]]); d=cv2.warpAffine(dep,M,(W,H),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE); v=cv2.warpAffine(mv,M,(W,H),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE); b=d<e-1e-4; e[b]=d[b]; r[b]=v[b]
    return r
for a in ad:
    cx,cy={'d-duz':(330.,50.),'d-acik':(760.,60.),'d-fener':(300.,45.),'d-doku':(620.,50.)}[a]
    for t in range(L):
        vx,vy=YOL[a][t]; cx+=vx; cy+=vy; f=pen(B[a],cx,cy); mv=np.zeros((H3,W3,2),'f4'); mv[...,0],mv[...,1]=(vx,vy) if t else (0,0); dep=np.full((H3,W3),.75,'f4'); kat=np.zeros((H3,W3),'u1')
        if a=='d-fener': r=((xx/S-330)/250)**2+((yy/S-170)/190)**2; f=f*(.28+.95*np.exp(-r))[...,None]
        s=1.4*np.sin(.9*t+.5); s0=1.4*np.sin(.9*(t-1)+.5); m=omuz(300,262+s,150)>0; g=pen(FIG[a],240,170-s); f[m]=g[m]; mv[m]=(0,-(s-s0)) if t else 0; dep[m]=.2; kat[m]=1
        jx,jy=JIT[t%16]; ix=np.clip(np.floor((np.arange(W)+.5+jx)*S).astype(int),0,W3-1); iy=np.clip(np.floor((np.arange(H)+.5+jy)*S).astype(int),0,H3-1); q=lambda z:z[iy][:,ix]
        c=q(f); n=rg.normal(0,1,(H,W,1)).astype('f4')*(1.1+.008*c.mean(-1,keepdims=True)); c=np.rint((c+n).clip(0,255)).astype('u1'); p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); d=q(dep); o.write(p); o.write(p); o.write(genislet(q(mv).astype('f4'),d).astype('<f2').tobytes()); o.write(d.astype('<f4').tobytes()); K.write(q(kat).tobytes())
o.close(); K.close(); json.dump(dict(ad=ad,W=W,H=H,L=L,yol={a:YOL[a] for a in ad},jit=JIT[:L],iz=list(range(len(ad))),isik={}),open(out+'.json','w')); print(ad)
