"""koru.py ONEK sahneler yontem:guc .. : YALNIZ yeni acilan seridin icinde (son 3 karede acilan yer) ayrinti ve renk korunuyor mu.
 ayr  : ciktinin ince ayrintisi (5x5'ten ince) / oyununkine orani                 pay : Gercek 2'nin NR ayrintisindan (ince) ne kadari var (izdusum)
 ort  : ayni, orta olcek (2-8 px)                                                  dE  : renk uzakligi (3x3, Lab), Gercek 2'ye
 L,a,b: ortalama kayma, Gercek 2'ye        kr : renk doygunlugu (a,b buyuklugu) / Gercek 2"""
import sys,os,numpy as np,cv2,olcgen as o
from eskicizgi import yolu
from multiprocessing import get_context
def is_(x):
    on,s,a=x; C=f'/dev/shm/{on}{s}'; S=o.Sinav(C+'.bin',{a:yolu(on,s,a)},C+'.g2'); V,G=S.oku(a),S.oku('G2'); H=[]; Z={k:[] for k in('vv','bb','vg','gg','v2','g2','dE','L','a','b','cv','cg','n')}
    for t in range(1,S.L):
        mv,ic,ek,band,hal,uz,xx,q=S.geo(0,t); H=[(o.tas(z,mv,cv2.INTER_NEAREST)*ic).astype('u1') for z in H]; H=[q]+H[:2]
        if t<3: continue
        w=(np.maximum.reduce(H)>0)&ek
        if w.sum()<300: continue
        v,g,b=V(0,t),G(0,t),S.gir(0,t); hp=lambda z:z-cv2.blur(z,(5,5)); mp=lambda z:cv2.GaussianBlur(z,(0,0),1.5)-cv2.GaussianBlur(z,(0,0),5.)
        # figure komsulugu disarida kalsin diye figur yerine duvar rengi konmaz; w zaten figurden 4 px uzak
        hv,hb,ev,eg=hp(v@o.LU)[w],hp(b@o.LU)[w],hp((v-b)@o.LU)[w],hp((g-b)@o.LU)[w]; mv_,mg=mp((v-b)@o.LU)[w],mp((g-b)@o.LU)[w]; lv,lg=o.lab(v)[w],o.lab(g)[w]; n=w.sum(); d=lv-lg
        for k,z in dict(vv=(hv**2).sum(),bb=(hb**2).sum(),vg=(ev*eg).sum(),gg=(eg**2).sum(),v2=(mv_*mg).sum(),g2=(mg**2).sum(),dE=np.linalg.norm(d,axis=-1).sum(),L=d[:,0].sum(),a=d[:,1].sum(),b=d[:,2].sum(),cv=np.linalg.norm(lv[:,1:],axis=-1).sum(),cg=np.linalg.norm(lg[:,1:],axis=-1).sum(),n=n).items(): Z[k].append(float(z))
    q={k:sum(v) for k,v in Z.items()}
    if not q['n']: return s,a,S.AD[0],[np.nan]*8
    n=q['n']; return s,a,S.AD[0],[(q['vv']/q['bb'])**.5,q['vg']/q['gg'],q['v2']/q['g2'],q['dE']/n,q['L']/n,q['a']/n,q['b']/n,q['cv']/max(q['cg'],1e-6)]
if __name__=='__main__':
    on=sys.argv[1]; sah=[int(x) for x in sys.argv[2].split(',')]; A=sys.argv[3:]
    with get_context('fork').Pool(2) as p: Z={(s,a):(n,r) for s,a,n,r in p.map(is_,[(on,s,a) for s in sah for a in A],chunksize=1)}
    print(f"{'yalniz serit':14s}"+''.join(f'{x:>8s}' for x in('ayr','pay','orta','dE','L','a','b','doyg')))
    for a in A: print(f'{a:14s}'+''.join('%8.3f'%np.nanmean([Z[(s,a)][1][j] for s in sah]) for j in range(8)))
    if os.environ.get('SAHNE'):
        for j,k in ((0,'ayr'),(1,'pay'),(2,'orta'),(3,'dE')):
            print('-- '+k+': '+' '.join(A))
            for s in sah: print(f'   {Z[(s,A[0])][0]:13s}'+''.join('%8.3f'%Z[(s,a)][1][j] for a in A))
