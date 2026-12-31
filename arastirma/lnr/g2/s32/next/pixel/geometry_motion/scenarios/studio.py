"""Development-only material and occlusion probes. Coordinates are chart units, not metres."""
import numpy as np

FAMILIES=('basalt-orb','slate-rod','mosaic-ring','charcoal-comb','fog-bevel','granite-rotor',
          'brick-arcs','sandstone-cog')
CONTROLS=('lamp','decoy','shadow','cover','hidden')
H,W,T=42,96,14
sin,cos=np.sin,np.cos


def grid():
    y,x=np.indices((H,W),dtype='d')
    return x-(W-1)/2,y-(H-1)/2


def rotate(x,y,r):
    return x*cos(r)-y*sin(r),x*sin(r)+y*cos(r)


def camera(i,t):
    # Pan both with and against the actor. Halt completely from k=9.
    k=min(t,9)
    pan=(.9,0,-1.8,.5,1.3,-.72,2.,-1.1)[i]
    turn=(.013,0,.023,-.017,.007,.013,-.034,.053)[i]
    return (pan*k,0. if i==1 else sin(k*.5)*1.8,turn*k,
            87. if i==1 else 90-4*sin(.35*k+i),1. if i==1 else 1.+.08*sin(.24*k+i))


def raster(x,y,i,t):
    a,b,r,_,pitch=camera(i,t)
    return rotate((x-a)/pitch,(y-b)/pitch,-r)


def world(x,y,i,t):
    a,b,r,_,pitch=camera(i,t)
    u,v=rotate(x*pitch,y*pitch,r)
    return u+a,v+b


def body(i,t):
    k=min(10,t)
    return ((-25,-27,-18,-24,-21,-29,-27,-23)[i]+k*(5.4,5,4.8,4.1,4.8,6.1,5.5,4.6)[i],
            (2.,0.,4.,3.,-4.,1.,5.,-5.)[i]*sin(.55*k),
            (.12,0.,-.18,.04,-.11,.22,.15,.18)[i]*k,24+3*sin(i+.6*k))


def local(x,y,i,t):
    a,b,r,_=body(i,t)
    return rotate(x-a,y-b,-r)


def position(x,y,i,t):
    a,b,r,_=body(i,t)
    u,v=rotate(x,y,r)
    return u+a,v+b


def profile(x,y,i):
    radius=np.hypot(x,y)
    angle=np.arctan2(y,x)
    if i==0:
        return radius<11,np.sqrt(np.maximum(121-radius**2,0))
    if i==1:
        return (abs(x)<6)&(abs(y)<19),np.sqrt(np.maximum(36-x*x,0))
    if i==2:
        return abs(radius-10)<4,np.sqrt(np.maximum(16-(radius-10)**2,0))
    if i==3:
        strand=x+.7*sin(y*.4)
        return (abs(strand)<11)&(abs(y)<17)&((strand%3)<1.15),.35*cos(2*strand)
    if i==4:
        edge=np.minimum(11-np.maximum(abs(x),abs(y)),(16-abs(x)-abs(y))*.71)
        return edge>0,3*np.tanh(edge*.5)
    if i==5:
        r=12+4*cos(4*angle)
        return (radius<r)&(radius>2.75),1.6*sin(4*angle)+cos(radius*.3)
    if i==6:
        q=np.minimum(abs(np.hypot(x-6,y)-8),abs(np.hypot(x+6,y)-8))
        return q<2.2,np.sqrt(np.maximum(2.2**2-q*q,0))
    if i==7:
        return (radius<12+1.4*np.sign(sin(13*angle)))&(radius>6),2*cos(13*angle)
    raise ValueError('unknown chart')


def rock(x,y,i):
    # Eight distinct wall profiles. Texture, height and material are in world space.
    if i==0:return .36*sin(x*.42+1.4*cos(.58*y))+.13*cos(2*x-y)
    if i==1:return .17*np.floor(3*sin(.41*y+.011*x*x))
    if i==2:return np.where((x%7<1)|(y%7<1),-.52,.14*cos(x*y*.019))
    if i==3:return .41*np.tanh(1.9*sin(.25*x+.38*y))
    if i==4:return .25*cos(.55*np.hypot(x,y))+.17*cos(y*.75)
    if i==5:return .24*sin(.71*x)*cos(1.8*y-.47*x)+.13*sin(.41*y)
    if i==6:return np.where(((x+6*np.floor(y/8))%12<1)|(y%8<1),-.5,.17)
    if i==7:return .42*sin(.72*y+.014*x*x)+.13*cos(.52*x+.98*y)
    raise ValueError('wall profile')


def wall(x,y,i,t):
    relief=rock(x,y,i)
    tint=np.array(((.37,.345,.31),(.10,.08,.065),(.79,.06,.024),(.25,.23,.21),
                   (.36,.39,.43),(.29,.33,.36),(.19,.052,.02),(.49,.32,.12)))[i]
    albedo=tint*(1+relief[...,None]*.56)
    if i==1:
        albedo[abs(x+9)<.51]=.98
    if i==2:
        albedo[np.floor(x/7)%2==0]=[.025,.027,.66]
    vec=rock(x+.25,y,i)-rock(x-.25,y,i)
    incident=np.clip(.75-.51*vec,.21,1.1)
    # Independent sharp moving shadow and stationary receiver texture.
    shade=(x+.7*y<(-10+2*t)) & (x+.7*y>(-16+2*t))
    incident[shade]*=.24
    flash=4. if t==6 and i in (0,4,6) else 1.
    direct=albedo*incident[...,None]*flash
    beam=((x-28)**2+(y+4)**2+900)
    # Additional point light at height 30 turns on and stays on.
    fill=albedo*np.array([1.,.75,.51])*((50. if t<5 else 420.)/beam)[...,None]
    return relief,direct,fill,shade


def material(x,y,i,t):
    # Orthographic front faces. The tip and colour rotate even when the centre barely moves.
    def slope(x,y):
        return profile(x,y,i)[1]
    nx,ny=rotate((slope(x-.04,y)-slope(x+.04,y))/.08,
                 (slope(x,y-.04)-slope(x,y+.04))/.08,body(i,t)[2])
    nz=1/np.sqrt(1+nx**2+ny**2)
    highlight=np.clip((.23*nx-.19*ny+.954)*nz,0,1)
    strip=.09+.37*(.5+.5*sin(.26*x+.34*y+nx*3))**4
    tint=np.array(((.93,.87,.81),(1.,1.,1.),(.015,.03,1.),(.023,.01,.005),
                   (.76,.81,.93),(.96,.62,.11),(.4,.1,.8),(.75,.85,.62)))[i]
    low=tint*(strip+.53*highlight**10)[...,None]
    high=tint*(strip+1.6*highlight**38)[...,None]
    if i==1:
        low*=2.7
        high*=3.2
    return low,high


def scene(i):
    if not 0<=i<len(FAMILIES):raise ValueError('unknown development family')
    px,py=grid()
    frames=[]
    for t in range(T):
        x,y=world(px,py,i,t)
        u,v=local(x,y,i,t)
        oc,h=profile(u,v,i)
        relief,x0,fill,shade=wall(x,y,i,t)
        low,high=material(u,v,i,t)
        # A separate shadow projection changes the physical twin target.
        shadow=profile(*local(x+11,y-3,i,t),i)[0]
        target=x0*np.where(shadow[...,None],.53,1.)+fill
        def encode(q):
            if i==4:q=.74*q+.26*np.array([.3,.37,.46])
            return q.clip(0,1).astype('f')
        a,b=encode(x0),encode(x0+fill)
        raw=encode(np.where(oc[...,None],low,x0))
        goal=encode(np.where(oc[...,None],high,target))
        distances=camera(i,t)[3]
        d0=distances-relief
        d=np.where(oc,distances-body(i,t)[3]-h,d0)
        age=np.zeros(oc.shape,np.uint8)
        unit=np.zeros((*oc.shape,3),'f')
        # Find the previous occupier at today's world point, using the true pose.
        # No model features receive its age, identity, colour, material or target.
        for k in range(t-1,-1,-1):
            a0,b0=local(x,y,i,k)
            qx,qy=raster(x,y,i,k)
            inside=(abs(qx)<=(W-1)/2)&(abs(qy)<=(H-1)/2)
            m=~oc&(age==0)&profile(a0,b0,i)[0]&inside
            if m.any():
                age[m]=t-k
                color=encode(material(a0[m],b0[m],i,k)[0])-a[m]
                mag=np.linalg.norm(color,axis=-1,keepdims=True)
                unit[m]=np.divide(color,mag,out=np.zeros_like(color),where=mag>1.e-5)
        if t:
            def backward(x,y):
                qx,qy=raster(x,y,i,t-1)
                return np.stack([qx-px,qy-py],-1).astype('f')
            v0=backward(x,y)
            flow=np.where(oc[...,None],backward(*position(u,v,i,t-1)),v0)
            z0=camera(i,t-1)[3]-relief
            z=np.where(oc,camera(i,t-1)[3]-body(i,t-1)[3]-h,z0)
            if t>=11:
                flow.fill(0)
                v0.fill(0)
        else:
            flow=v0=np.full((H,W,2),np.nan,'f')
            z=z0=np.full((H,W),np.nan,'f')
        pad=np.pad(oc,1,mode='edge')
        edge=np.any(np.lib.stride_tricks.sliding_window_view(pad,(3,3))!=oc[...,None,None],axis=(2,3))
        frames.append(dict(x=raw,t=goal,x0=a,t0=b,d=d.astype('f'),d0=d0.astype('f'),
                           v=flow,v0=v0,z=z.astype('f'),z0=z0.astype('f'),unit=unit,age=age,
                           object=oc,edge=edge,shadow=shade|shadow))
    return {k:np.stack([q[k] for q in frames]) for k in frames[0]}


def control(kind,distance):
    """Four matched observation changes and a 5th hidden emission control."""
    if kind not in CONTROLS or distance not in (30,60,90):raise ValueError('control')
    py,px=np.indices((28,208),dtype='f')
    px-=103.5
    py-=13.5
    centre=(abs(px)<7)&(abs(py)<7)
    glass=(abs(px-distance)<7)&(abs(py)<10)
    wall_rgb=(.18+.02*sin(.49*py+.6*px))[...,None]*np.array([1,.9,.65],'f')
    x=np.stack((wall_rgb,wall_rgb))
    d=np.full(x.shape[:-1],90,'f')
    v=np.zeros((*d.shape,2),'f')
    strength=np.zeros((2,1,1,1),'f')
    if kind in ('lamp','hidden'):
        strength[1]=.6
        x[:,glass]=.1
        if kind=='lamp':x[1,glass]=[1,.72,.35]
        d[:,glass]=65
    if kind=='cover':
        strength[:]=.6
        x[0,glass]=[1,.72,.35]
        x[1,glass]=[.026,.029,.034]
        d[0,glass],d[1,glass]=65,63
    if kind=='decoy':
        x[1,glass]=[1,.72,.35]
        d[1,glass]=61
        v[1,glass,0]=-7
    if kind=='shadow':
        x[:,glass]*=.19
        x[1,glass]=[.41,.39,.35]
        d[1,glass]=62
        v[1,glass,0]=-8
    power=1200/((px-distance)**2+py**2+625)
    t=x+strength*power[None,...,None]*wall_rgb
    t[:,glass]=x[:,glass]
    return dict(x=x,t=t.clip(0,1).astype('f'),d=d,v=v,centre=centre)
