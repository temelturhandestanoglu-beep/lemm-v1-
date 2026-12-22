"""Independent replay. Sade.hazirla drives only this crosscheck. No fitting."""
from collect import *
from ortak import Ortak, repair_weight
def fill(d,wt):
    h,w=wt.shape
    p=np.dstack((d*wt[...,None],wt))
    l=[]
    for i in range(6):
        p=cv2.resize(p,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA)
        l.append(cv2.resize(p,(w,h),interpolation=cv2.INTER_LINEAR))
    top=l.pop()
    e=np.divide(top[...,:3],top[...,3:],out=np.zeros_like(d),where=top[...,3:]>1e-4)
    for v in reversed(l):e=v[...,:3]+(1-v[...,3:])*e
    return e
def weight(age,slot):
    y,x=np.mgrid[:age.shape[0],:age.shape[1]]
    region=np.clip((9.-age.astype('f'))*.5,0,1)
    if slot:region*=np.clip(age.astype('f')-1,0,1)
    n=sum((np.take(np.take(age,y0,axis=0,mode='clip'),x0,axis=1,mode='clip')<9).astype('f') for y0 in (y[:,0]-3,y[:,0],y[:,0]+3) for x0 in (x[0]-3,x[0],x[0]+3))
    return region*np.clip((n/9-.55)/.25,0.,1.)
def replay(f,answers,ph):
    raw=iter(answers.astype('f'));o=sade.Sade();std=Ortak()
    def call(g,p):return next(raw)*255
    h,w=f.x.shape[1:3]
    yy,xx=np.mgrid[:h,:w].astype('f');age=np.full((h,w),12,'f')
    rows=[];ages=[]
    for t,x in enumerate(f.x):
        mv=backward(f,t);j=(t+ph)%2
        if t==0:
            result=o.kare(x*255,mv,call)/255
            rows.append(np.stack([result]*3));ages.append(age);continue
        if t==1 and ph:o.t+=1
        (a,b),T=sade.hazirla(x*255,o.x,mv,o.mv,o.y)
        sx,sy=xx+mv[...,0],yy+mv[...,1]
        inside=(sx>=0)&(sx<w)&(sy>=0)&(sy<h)
        l,lprev=[cv2.blur(u@sade.LW,(3,3)) for u in (x,o.x/255)]
        em,es=np.abs(l-sade.tasi(lprev,sx,sy,cv2.BORDER_REPLICATE)),np.abs(l-lprev)
        stay=sade._s(0.,.03,em-es)
        moved=[(m+(u-m)*stay[...,None])/255 for u in o.y for m in [sade.tasi(u,sx,sy,cv2.BORDER_CONSTANT)]]
        src=np.where(stay>.5,age,cv2.remap(age,sx,sy,cv2.INTER_NEAREST))
        age=np.where(inside,np.where(T<.5,1,np.minimum(src+1,12)),12).astype('f')
        ages.append(age)
        a0=o.kare(x*255,mv,call)
        F=o.y[j]/255
        old,other=[(a,b)[u]/255 for u in (j,1-j)]
        r=repair_weight(F,old,T)
        missing=other+.6*r*(F-old)
        sa=x+F+missing
        base=std(x,F,old,other,T,mv,stay,j)
        A=other if j else F
        Wr=np.clip((age-9)*.5,0,1)*np.clip(T*2-1,0,1)
        R=moved[1]-gain(x*255,moved[0]*255)*moved[0]
        P=gain(x*255,A*255)*A+.5*fill(R,Wr)
        wgt=weight(age,j)[...,None]
        reg=sa+wgt*((A+P)-(F+missing))
        rows.append(np.stack([base,sa.clip(0,1),reg.clip(0,1)]))
    return np.stack(rows,axis=1),np.array(ages,dtype='u1')
def main():
    d=Path('bol/cpu');d.mkdir(exist_ok=True)
    for k in range(20,30):
        for kind in ['obj','empty','twin']:
            dest=d/f'{kind}{k}.npz';s=root/'bol'/'cache'/dest.name
            if dest.exists() or not s.exists():continue
            with np.load(s) as z:ab=z['answers']
            f=inputs(k,kind)
            (v,ages),(v2,bges)=[replay(f,ab[ph],ph) for ph in range(2)]
            assert np.array_equal(ages,bges)
            if kind!='empty':
                with np.load(f'twin/{k}.npz')as z:assert np.max(abs(v[1,:10]-z['sade'][int(kind=='twin')]))<1e-5
                with np.load(f'twin/phase{k}.npz')as z:assert np.max(abs(v2[1,:10]-z['sadeA'][int(kind=='twin')]))<1e-5
            save_private(dest,frames=np.stack([v,v2]).astype('f2'),ages=ages)
            print(time.strftime('%T'),dest,flush=True)
if __name__=='__main__':main()
