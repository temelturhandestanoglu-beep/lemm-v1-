"""sinav3_veri.py CIKTI : ekstrapolasyonun siyah tabani icin sinav. Yedi yeni sahne, 640x384, 8 bit, 3 kare. Bes sahnenin siyahi
kaynagin kendi siyahidir (karartma yok); 'hangar' eski oyunlarin ezilmis siyahini taklit eder (sentetik). Kareler depoya konmaz."""
import sys,json,numpy as np,cv2
out=sys.argv[1]; W,H,L=640,384,3
F='/home/claude/work/repo/external/FidelityFX-SDK/docs/samples/media/'
oku=lambda p,k=1.:cv2.resize(cv2.imread(p),None,fx=k,fy=k,interpolation=cv2.INTER_AREA)[...,::-1].astype('f4')
kaydir=lambda im,x,y,ax,ay=0:[(im[y+ay*t:y+ay*t+H,x+ax*t:x+ax*t+W],np.broadcast_to(np.array([ax if t else 0,ay if t else 0],'f4'),(H,W,2))) for t in range(L)]
S={}
S['oda']=kaydir(oku(F+'lens/lens-sample.jpg',.4),235,60,3)
S['revak']=kaydir(oku(F+'brixelizergi/sample.png',.4),230,40,4)
S['araba']=kaydir(oku(F+'hybrid-reflections/hybrid-reflections.jpg',.4),250,60,3,1)
S['hangar']=kaydir(np.clip((oku(F+'variable-shading/variable-shading.jpg',.4)-14)*1.06,0,255),240,50,4)
S['kart']=kaydir(oku(F+'parallel-sort/parallel-sort.jpg',.4),370,40,4,2)
S['lamba']=kaydir(oku(F+'luma-preserving-mapper/LPM.png',.4),60,60,3)
k=cv2.imread('/home/claude/hale/kare/Lemmylevni-Kareler/20261211-023640-renk/kare-000.png')[...,::-1].astype('f4'); S['waw-duraklat-2']=kaydir(k,600,0,0)  # oyunun kendi karesi (gri kayit)
o=open(out,'wb')
for a in S:
    for im,mv in S[a]:
        assert im.shape==(H,W,3),(a,im.shape); im=np.clip(np.rint(im),0,255).astype('u1'); p=np.dstack([im,np.full((H,W),255,'u1')]).tobytes(); o.write(p); o.write(p); o.write(mv.astype('<f2').tobytes()); o.write(np.full((H,W),.5,'<f4').tobytes())
o.close(); json.dump(dict(ad=list(S),W=W,H=H,L=L),open(out+'.json','w')); print(list(S))
