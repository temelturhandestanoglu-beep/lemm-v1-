"""kural.py sahne t : 0. adimin kabul sinavi islemcide (il.comp ile ayni satirlar); acilan seritte hangi istisna ne kadar"""
import sys; s0=int(sys.argv[1]) if len(sys.argv)>1 else 0
sys.argv=['x','kz',str(s0),'S2']; exec(open('/home/claude/sade/kal/kaskolc.py').read().split("if __name__=='__main__'")[0])
ss=lambda a,b,x:(lambda u:u*u*(3-2*u))(np.clip((x-a)/(b-a),0,1)); LW3=LW
def mvv(t): return np.frombuffer(g[s*L+t,P*8:P*12].tobytes(),'<f2').reshape(H,W,2).astype('f4')
yy,xx=np.mgrid[:H,:W].astype('f4')
def orn(im,qx,qy): return cv2.remap(im,np.clip(qx,0,W-1),np.clip(qy,0,H-1),cv2.INTER_LINEAR)
def sinav(t,tam=False):
    b=gir(t)/255; pr=gir(t-1)/255; mv=mvv(t); qx=xx+mv[...,0]; qy=yy+mv[...,1]; ic=(qx>=-.5)&(qy>=-.5)&(qx<=W-.5)&(qy<=H-.5)
    B9=lambda x:cv2.blur(x,(3,3),borderType=cv2.BORDER_REPLICATE)
    lb=B9(b@LW); lp=B9(pr@LW); em=np.abs(lb-orn(lp,qx,qy)); es=np.abs(lb-lp); stay=ss(0,.03,em-es)
    hi=cv2.dilate(b,k(3)); lo=cv2.erode(b,k(3)); pq=orn(pr,qx,qy); ref=pq*(1-stay[...,None])+pr*stay[...,None]
    err=np.abs(b-ref).max(-1); edge=(hi-lo)@LW; bad=np.maximum(ss(.025,.10,np.minimum(es,em)),ss(.04,.15,err-.18*edge)); t0=1-bad
    v=mv; vq=np.dstack([orn(mv[...,0],qx,qy),orn(mv[...,1],qx,qy)]); vq=mv[np.clip(np.rint(qy),0,H-1).astype(int),np.clip(np.rint(qx),0,W-1).astype(int)]
    def grad(ix,iy,d):
        f=lambda ax,ay:mv[np.clip(iy+ay,0,H-1),np.clip(ix+ax,0,W-1)]
        return (f(2,0)-f(-2,0))/4*d[...,:1]+(f(0,2)-f(0,-2))/4*d[...,1:]
    ix,iy=xx.astype(int),yy.astype(int); jx=np.clip(np.rint(qx),0,W-1).astype(int); jy=np.clip(np.rint(qy),0,H-1).astype(int)
    lvv=np.linalg.norm(v,axis=-1); cm=.5*lvv; cl=lambda x:(lambda l:np.where((l>cm)[...,None],x*(cm/np.maximum(l,1e-6))[...,None],x))(np.linalg.norm(x,axis=-1)); N=lambda x:np.linalg.norm(x,axis=-1)
    gp=grad(ix,iy,v); gq=grad(jx,jy,v); dv=np.minimum.reduce([N(vq-v),N(vq-v-cl(gp)),N(vq-v-cl(gq)),N(vq-v-cl(.5*(gp+gq)))])
    tv0=1-ss(.5+.05*lvv,2+.15*lvv,dv); tv=tv0*(1-stay)+stay; o=np.maximum(ref-hi,lo-ref).max(-1); tb=1-ss(.02,.06,o); tr=np.minimum.reduce([t0,tv,tb]); tr[~ic&(stay==0)]=0
    return dict(em=em,es=es,stay=stay,t0=t0,tv0=tv0,tv=tv,tb=tb,tr=tr,qx=qx,qy=qy)
if __name__=='__main__':
    T=[]
    for t in range(3,13):
        d=sinav(t); ek,q,icc,di,cz=bolge(t); band=(q>0)&ek; T.append([[f(d['stay'][m]) for f in(lambda x:(x>.9).mean(),lambda x:((x>.1)&(x<=.9)).mean(),lambda x:(x<=.1).mean())]+[(d['tv0'][m]<.1).mean(),(d['tr'][m]>.9).mean(),(d['tr'][m]<.1).mean()] for m in(band,cz)])
    T=np.mean(T,0)*100
    for ad,r in zip(('acilan serit','eski kask siniri'),T): print(f'{ad:16s}: yerinde sayilan (HUD istisnasi) %{r[0]:.0f}, yarim %{r[1]:.0f}, tasinan %{r[2]:.0f} | hareket sinavi tek basina red %{r[3]:.0f} | sonuc: kabul %{r[4]:.0f}, red %{r[5]:.0f}')
