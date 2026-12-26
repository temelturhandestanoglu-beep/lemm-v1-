"""Explore frame-local controls without reading a history, on one repeated scene."""
import sys,json
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'denge'))
import proxy as p
from proxy import np,m,smooth,mix,st
def pieces(x,a,n,b,z):
    y=(x@np.array([.25,.5,.25]))[...,None]
    c=np.ptp(x,-1,keepdims=True)
    k=smooth(.12,.24,y);h=smooth(3.001/255.,5./255.,c)
    A=n-a;B=z-b
    def grey(w):return np.mean(w,axis=-1,keepdims=True)
    hi=.625*A-.25*B
    detail=1.75*B+hi-grey(hi)
    u=.45*a-.95*b
    dc=-.125*a+.95*b+u-grey(u)
    bright=.25*a+.32*b+B+.125*A
    return y,c,k,h,dc,detail,bright
def scan(x,a,n,b,z):
    y,c,k,h,dc,detail,bright=pieces(x,a,n,b,z)
    g=smooth(5/255,14/255,c)
    norm=lambda v:np.max(abs(v),-1,keepdims=True)
    z0=norm(a-b);act=norm(b)
    sig=norm(dc)
    plans={'balance':g,'zero':0.,'always':1.,'h':h,'half':.5*h,
       'smooth':np.minimum(1.,np.maximum(0.,(c*255.-3.)/16.)),
       'strong':h*smooth(.5,2.,sig*255),
       'diff':h*smooth(.05,.85,z0*255),
       'y':h*smooth(.04,.13,y),
       'soft':smooth(3./255.,18./255.,c),
       'glow':smooth(3./255.,33./255.,c),
       'floor':.33*h+.67*g,
       'peak':smooth(.8,3.,act*255)*h,
       'prod':np.minimum(1.,c*255/14.),
       'common':(1.-smooth(1.,4.,255*norm(a-b)))*h,
       'luma':smooth(.008,.105,y),
       'cap':np.clip(255*c-3.1,0,1)*np.clip(255*y/33.,0.,1.)}
    for name,v in plans.items():yield name,m.clipc((1-k)*(dc*v+detail*h)+k*bright)
def probe(root):
    out={}
    for style in ('standard','natural','cinematic'):
        t=p.prep(root,style)
        x,_,_,_,a,n,b,z,_,n3,base=t
        mask=(x@np.array([.25,.5,.25]))<=.105
        small=mask|((np.indices(mask.shape)[2]%10)==0)
        mask2=mask[small];base=base[small];n3=n3[small]
        for key,d in scan(*[v[small] for v in (x,a,n,b,z)]):
            err=(np.clip(base+d,0,1)-n3)[mask2]*255
            out.setdefault(key,[]).extend([np.mean(err**2)**.5,np.mean((err[...,[0,2]]-err[...,1:2])**2)**.5])
        print(style,flush=True)
    for k,v in out.items():print(k,*(round(x,4) for x in v))
def batch(t):
    x,A,B,u,s,other,own,trust,age,mv=t
    a,n,b,z=mix.parts(*((other,B-A) if s else (A-x,other)))
    return {k:np.clip(B+u+d,0.,1.) for k,d in scan(x,a,n,b,z)}
if __name__=='__main__':probe(Path(sys.argv[1]))
