"""yeni_gercek.py CIKTI : gercek oyun/ornek resimlerinden 640x384 pencereler, tam piksel kayma, dogru vektor (8 bit, derinliksiz). 8 sahne x 5 kare. WaW karesi yalniz yerelde kullanilir."""
import sys,json,numpy as np,cv2
out=sys.argv[1]; W,H,L=640,384,5; M='/home/claude/src112/external/FidelityFX-SDK-v2/docs/samples/media/'; I='/home/claude/sade/kaynak/images/'; WW='/home/claude/hale/kare/Lemmylevni-Kareler/20261211-023713-derinlik/kare-000.png'
A=lambda f,s=1.:(lambda a:a if s==1 else cv2.resize(a,None,fx=s,fy=s,interpolation=cv2.INTER_AREA if s<1 else cv2.INTER_CUBIC))(cv2.imread(f)[...,::-1])
K1=lambda n:WW.replace('kare-000',n)
S={'n-yansima':(A(M+'hybrid-reflections/hybrid-reflections.png',.6),700,250,(4,0)),'n-golge':(A(M+'variable-shading/variable-shading.png',.55),620,200,(-3,0)),'n-bulanik':(A(M+'blur/blur.png',.45),700,300,(3,1)),'n-sssr':(A(M+'stochastic-screen-space-reflections/sssr-sample.jpg',.8),700,330,(-4,0)),
   'n-gemi':(A(I+'christmas.png'),150,60,(3,0)),'n-bar':(A(I+'cas.png')[:,:800],80,150,(2,0)),'n-waw':(A(K1('kare-025')),20,200,(5,0)),'n-mercek':(A(M+'lens/lens-sample.jpg',.55),650,250,(-3,0))}
o=open(out,'wb'); K=open(out+'.kat','wb'); rg=np.random.default_rng(6)
for ad,(a,x,y,(vx,vy)) in S.items():
    pass
    for t in range(L):
        X=int(np.clip(x+vx*t,0,a.shape[1]-W)); Y=int(np.clip(y+vy*t,0,a.shape[0]-H)); c=a[Y:Y+H,X:X+W]; assert c.shape==(H,W,3),(ad,c.shape); X0=int(np.clip(x+vx*(t-1),0,a.shape[1]-W)) if t else X
        p=np.dstack([c,np.full((H,W),255,'u1')]).tobytes(); o.write(p); o.write(p); mv=np.zeros((H,W,2),'<f2'); mv[...,0]=X-X0; o.write(mv.tobytes()); o.write(np.full((H,W),.5,'<f4').tobytes()); K.write(np.zeros((H,W),'u1').tobytes())
json.dump(dict(ad=list(S),W=W,H=H,L=L,yol={q:[(S[q][3][0] if t else 0,0) for t in range(L)] for q in S},iz=list(range(len(S))),isik={}),open(out+'.json','w')); print(list(S))
