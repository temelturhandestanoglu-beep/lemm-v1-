"""baski.py ADLAR [sahneler] : onceki karedeki kaskin resmi (kenar + parlaklik) yeni acilan seride ne kadar basilmis.
Serit icinde gorunur katki (cikti-girdi) ince ayrintisinin, 1 kare onceki resmin (hareketle tasinmis) ince ayrintisina baglanimi. 0 = baski yok.
cizgi: sinirdaki 5 px halkada, duvarin kendi dalgasi (24 px otesindeki es halka) cikarilmis rms."""
import sys; B_ad=sys.argv[1].split(','); B_s=[int(x) for x in (sys.argv[2] if len(sys.argv)>2 else '0,1,2').split(',')]
import multiprocessing as mp, numpy as NP
def bir(s0):
    sys.argv=['x','kz',str(s0),'S2']; G=dict(__name__='k'); exec(open('/home/claude/sade/kal/kaskolc.py').read().split("if __name__=='__main__'")[0],G)
    np,cv2,W,H,L,LW,k,V=G['np'],G['cv2'],G['W'],G['H'],G['L'],G['LW'],G['k'],G['V']; R={}
    ince=lambda x,m,sg:x-cv2.GaussianBlur(x*m,(0,0),sg)/np.maximum(cv2.GaussianBlur(m.astype('f4'),(0,0),sg),.04)
    on=[]
    for t in range(4,L):
        kt=(G['der'](t)<.5).astype('u1'); k1=(G['der'](t-1)<.5).astype('u1'); T=np.float32([[1,0,V],[0,1,0]]); q=cv2.warpAffine(k1,T,(W,H),flags=cv2.INTER_NEAREST); ek=cv2.dilate(kt,k(9))==0; ek[:, :70]=False; ek[:, -4:]=False
        band=(q>0)&ek; pr=G['gir'](t-1)@LW; pw=cv2.warpAffine(pr,T,(W,H)); b=G['gir'](t); hal=(cv2.dilate(q,k(7))-cv2.erode(q,k(5))>0)&ek
        q2=cv2.warpAffine(k1,np.float32([[1,0,V+np.sign(V)*24],[0,1,0]]),(W,H),flags=cv2.INTER_NEAREST); uz=(cv2.dilate(q2,k(7))-cv2.erode(q2,k(5))>0)&ek&(cv2.dilate(q,k(15))==0)
        x=ince(pw,q.astype('f4')*1.,3.)*band; x=np.clip(x,-40,40); on.append((t,ek,band,x,b,hal,uz))
    for a in B_ad:
        S=[0,0]; C=[];U=[]
        for t,ek,band,x,b,hal,uz in on:
            c=G['cik'](a,t)
            if c is None: continue
            d=(c-b)@LW; y=ince(d,ek.astype('f4'),5.); bi=ince(b@LW,ek.astype('f4'),5.)
            A=np.stack([x[band],bi[band],np.ones(band.sum())],1); cf=np.linalg.lstsq(A,y[band],rcond=None)[0]; S[0]+=abs(cf[0])*np.sqrt((x[band]**2).mean()); S[1]+=1
            yy=cv2.blur(y-cf[1]*bi,(3,3)); C.append((yy[hal]**2).mean()); U.append((yy[uz]**2).mean() if uz.sum()>200 else np.nan)
        if S[1]: R[a]=(S[0]/S[1],np.sqrt(np.mean(C)),np.sqrt(np.nanmean(U)))
    return s0,R
if __name__=='__main__':
    with mp.Pool(1) as p: Q=dict(p.map(bir,B_s))
    print('ad       '+''.join(f'| sahne {s}: baski  cizgi (olagan) ' for s in B_s)+'| cizgi-olagan ort')
    for a in B_ad:
        r=''; f=[]
        for s in B_s:
            if a in Q[s]: b,c,u=Q[s][a]; r+=f'|        {b:.3f}   {c:.2f}  ({u:.2f})  '; f.append(NP.sqrt(max(c*c-u*u,0)))
            else: r+='|          -      -     -     '
        print(f'{a:9s}{r}| {sum(f)/max(len(f),1):.2f}')
