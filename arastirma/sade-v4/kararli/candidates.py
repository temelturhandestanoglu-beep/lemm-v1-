"""Display equations for the full-support CPU check. No wall repair or missing-support path."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'denge'))
import proxy as old
from proxy import m,mix,smooth,np
def pieces(x,a,n,b,z,nb,nx):
    y=(x@np.array([.25,.5,.25]))[...,None]
    c=np.ptp(x,-1,keepdims=True)
    k=smooth(.12,.24,y)
    h=smooth(3.001/255.,5./255.,c)
    g=smooth(5./255.,14./255.,c)
    A=n-a;B=z-b
    def opp(v):return v-np.mean(v,axis=-1,keepdims=True)
    def original(G,H):
        return G*(-.125*a+.95*b)+1.75*H*B+opp(G*(.45*a-.95*b)+H*(.625*A-.25*B))
    def shade(bd):
        return .19*a+.3095*b+.105*A+1.12*bd+opp(.0975*a-.21575*b+.27*A+.13*bd)
    ranges=[np.max(abs(x-other),-1,keepdims=True) for other in nx]
    t=sum(ranges)-np.maximum.reduce(ranges)
    w=np.maximum(smooth(.02/255.,.30/255.,t),smooth(12./255.,20./255.,c))
    bound=.25*sum(np.clip(r-b,-2/255.,2/255.) for r in nb)
    dc=.25*a+.32*b
    def final(d,bd=B,high=dc):return m.clipc((1.-k)*d+k*(high+bd+.125*A))
    bal=original(g,h)
    tone=shade(B)
    extra=dict(ramp=final(original(np.clip((c*255.-3.1)/16.,0.,1.),h)),
               wide=final(original(smooth(3.10/255.,18./255.,c),h)),
               constant=final(original(1.,h)),grain=final(w*original(1.,1.)),
               tone=final(w*tone),limited=final(w*shade(bound),bound))
    clampdc=np.clip(dc,-1.75/255.,1.75/255.)
    arc=np.clip(.375*a+.1875*b,-1.9375/255.,1.9375/255.)+.5*A+.5*B
    extra.update(pulse=final(bal,high=clampdc),beam=final(w*tone,high=clampdc),
                 arc=m.clipc((1-k)*w*tone+k*arc))
    hi=np.maximum.reduce([x,*nx]).max(-1,keepdims=True)
    lo=np.minimum.reduce([x,*nx]).min(-1,keepdims=True)
    g2=smooth(6.001/255.,24./255.,hi-lo)
    h2=smooth(6.001/255.,11./255.,hi-lo)
    low=g2*(-.125*a+.95*b)+1.75*h2*B+opp(g2*(.45*a-.95*b)+h2*.625*A)
    more=.625*a-.125*b+.875*A+.25*B
    extra.update(lead=m.clipc((1-k)*w*tone+k*more),span=final(low),
                 pivot=m.clipc((1-k)*low+k*more))
    weight=smooth(2/255.,3.5/255.,np.min(abs(a),-1,keepdims=True))
    hot=.1875*a+.375*b-.125*A+.875*B
    lift=1.25*a-.75*b+.875*A+.25*B
    high=hot+(lift-hot)*weight
    w2=np.maximum(smooth(3.001/255.,11./255.,t),smooth(12./255.,20./255.,c))
    extra.update(soft=m.clipc((1-k)*w*tone+k*high),shade=m.clipc((1-k)*low+k*high),
                 slope=m.clipc((1-k)*w2*tone+k*high))
    high2=hot+weight*np.clip(lift-hot,-1.5/255.,1.5/255.)
    extra.update(guard=m.clipc((1-k)*w*tone+k*high2),plain=m.clipc((1-k)*bal+k*high2),
                 fence=m.clipc((1-k)*h*w*tone+k*high2))
    return final(bal),extra
def all_terms(t):
    x,A,B,u,s,other,own,trust,age,mv=t
    p,q=(other,B-A) if s else (A-x,other)
    a,n,b,z=mix.parts(p,q)
    return pieces(x,a,n,b,z,m.star(b),m.star(x))
def batch(t):
    base=t[2]+t[3]
    return {name:np.clip(base+d,0.,1.) for name,d in all_terms(t)[1].items()}
def with_control(t):
    base=t[2]+t[3]
    bal,more=all_terms(t)
    return {name:np.clip(base+d,0.,1.) for name,d in dict(balance=bal,**more).items()}
