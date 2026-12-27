"""A held-out analytic stimulus: rotating subpixel wires on a moving dark plane."""
import hashlib
import numpy as np

H,W = 30,48
Y,X = np.indices((H,W),dtype=float)
CORE = (X>=6)&(X<W-6)&(Y>=5)&(Y<H-5)
RATES = (24,48,72,120)
PROFILES = ('exposure','matrix','shoulder')
GUIDES = ('true','late','drop')
PIVOT = np.array([22.,15.])


def transfer(x,mode):
    y=(x@np.array([.22,.68,.10]))[...,None]
    z=x*(1.-x)
    if mode=='exposure':
        a=(.115-.21*y)+np.array([.026,-.012,.021])
        result=x+z*a
    elif mode=='matrix':
        chroma=x[...,[1,2,0]]-x[...,[2,0,1]]
        result=x+z*(np.array([-.085,.079,.064])+.46*chroma)
    elif mode=='shoulder':
        result=x+z*(.21*np.tanh((y-.13)*15.)+np.array([.014,.032,-.031]))
    else:raise ValueError(mode)
    assert np.isfinite(result).all() and result.min()>=0. and result.max()<=1.
    return result


def warp(array,flow):
    x = np.clip(X+flow[...,0],0.,W-1.)
    y = np.clip(Y+flow[...,1],0.,H-1.)
    left=x.astype(int)
    top=y.astype(int)
    right=np.minimum(W-1,left+1)
    bottom=np.minimum(H-1,top+1)
    a,b = (x-left)[...,None],(y-top)[...,None]
    return ((1.-b)*((1.-a)*array[top,left]+a*array[top,right])+
                b*((1.-a)*array[bottom,left]+a*array[bottom,right]))


def geometry(t):
    # Physical scene at time t. Motion stops sharply for 1/6 second.
    path=np.clip(t,0.,.25)+.6*np.clip(t-5./12.,0.,.25)
    theta=2.7*path
    c,s = np.cos(theta),np.sin(theta)
    u,v = X-PIVOT[0], Y-PIVOT[1]
    a,b = u*c+v*s,-u*s+v*c
    wire=np.clip(1.025-abs((a+3.25)%6.5-3.25),0.,1.)
    wire*=np.clip(15.-np.sqrt(a*a+b*b),0.,1.)
    camera=path*np.array([8.5,-5.25])
    grain=np.sin((X+camera[0])*1.5)*np.cos((Y+camera[1])*1.2)
    wall=np.array([19.,16.,22.])+grain[...,None]*np.array([1.7,2.4,1.1])
    tint=np.array([134.,58.,41.])
    if t>=.75:
        wall=np.array([40.,51.,31.])+grain[...,None]*np.array([6.,2.,5.])
        tint=np.array([37.,103.,187.])
    rgb=wall+wire[...,None]*(tint-wall)
    if .5<=t<7./12.:rgb=rgb*1.28+16.
    return np.rint(rgb)/255.,wire,theta,camera


def sequence(hz,guide):
    frames=[]
    last=geometry(-1.)
    last_move=np.zeros((H,W,2))
    for i in range(-4,hz+1):
        t=i/hz
        x,alpha,theta,camera=geometry(t)
        da=last[2]-theta
        u,v=X-PIVOT[0],Y-PIVOT[1]
        c,s=np.cos(da),np.sin(da)
        motion=np.stack([(c-1.)*u-s*v,s*u+(c-1.)*v],-1)
        dominant=np.where((alpha>=.5)[...,None],motion,camera-last[3])
        guide_move = {'true':dominant,'late':last_move,'drop':np.zeros_like(dominant)}[guide]
        mask=dict(all=CORE,open=CORE&(alpha==0.)&(last[1]>.1),thin=CORE&(alpha>0.)&(alpha<1.))
        for name,active in [('stop',.25<t<=5./12.),('light',.5<=t<.625),('cut',.75<=t<.75+3./hz),('end',i>hz-3)]:
            mask[name]=CORE&active
        frames.append((x,guide_move,mask))
        last=(x,alpha,theta,camera)
        last_move=dominant
    return frames


def check():
    h=hashlib.sha256()
    z=np.stack([X,Y,X+Y],-1)
    assert np.array_equal(warp(z,np.zeros((H,W,2))),z)
    np.testing.assert_allclose(warp(z,np.broadcast_to([.25,-.5],(H,W,2)))[CORE],
                               z[CORE]+[.25,-.5,-.25],rtol=0.,atol=1.e-12)
    for hz in RATES:
        ref=sequence(hz,'true')
        for key in ref[0][2]:assert sum(f[2][key].sum() for f in ref[4:])>0
        for guide in GUIDES:
            for r,f in zip(ref,sequence(hz,guide),strict=True):
                assert np.array_equal(r[0],f[0])
                for a in (*f[:2],*f[2].values()):h.update(a.tobytes())
            for mode in PROFILES:
                for x,_,_ in ref:
                    for _ in range(3):x=transfer(x,mode)
                    h.update(x.tobytes())
    return h.hexdigest()


if __name__=='__main__':print(check())
