"""Independent motion and native-density checks for the field renderer."""
import numpy as np
from . import probe as p

EVENTS=("still","still","still","slow","slow","slow","slow","fast","fast","fast",
        "hold","hold","hold","return","return","return","dark","hard","sky","fog",
        "flash","bounce","cross","cut")
SWITCHES=("fill","shadow","tint","contact","highlight","roughness","radiosity")
W,H=128,88


def neutral(casts):
    """Analytic test of a lit gray plate with a raised, visible shutter."""
    y,x=np.indices((p.SIDE,p.SIDE),dtype="d")-43.5
    panel=(x>=14)&(x<24)&(abs(y)<18)
    rgb=np.where(panel,.07 if casts else .8,.36)
    # Direction (1,0,1) at the receiver. Back face of a display does not block
    # this light in the null test, which places the display flush with the wall.
    z=18 if casts else 0
    shadow=(x+z>=14)&(x+z<24)&(abs(y)<18)&~panel
    def gray(v):
        return np.repeat(v[...,None],3,-1).astype("f")
    return dict(x=gray(rgb),t=gray(np.where(shadow,.13,rgb)),shadow=shadow,mask=p.MASK.copy())


def pose(spec,k):
    if type(k) is not int or not 0<=k<len(EVENTS):
        raise ValueError("frame index")
    # Different arc curvature and direction across families, not a seed replay.
    advance=(0,0,0,.36,.71,1.19,1.6,6,12,18,18,18,18,13,6,0,0,0,0,0,0,0,-3,12)[k]
    a=.011*spec["id"]+.08
    direction=1 if spec["index"]%2 else -1
    route=list(p.FAMILIES).index(spec["split"])
    tx=advance*np.cos(a)*direction
    ty=(np.sin(a)*advance, .012*advance**2, np.sin(.2*advance)*6)[route]
    theta=advance*(.004+.00053*spec["id"])*direction
    return np.cos(theta),np.sin(theta),tx,ty


def _view(spec,k,w,h,row,stop,pitch):
    v,u=np.mgrid[row:stop,:w].astype("d")
    u=(u-(w-1)/2)*pitch
    v=(v-(h-1)/2)*pitch
    c,s,tx,ty=pose(spec,k)
    return c*u-s*v+tx,s*u+c*v+ty


def walls(spec,recursive=True):
    """Two off-frame Lambertian wall patches, center-to-center form factors."""
    dx=184.
    area=108*48.
    factor=area/(np.pi*dx*dx)
    t=spec["phase"]
    rho=np.array([[.75,.42+.17*np.cos(t),.29],[.28,.52,.76]])
    source=np.array([[.34,.31,.25],[.24,.29,.32]])
    # L1 = S1 + rho1 F L2, L2 = S2 + rho2 F L1. Sum the infinite series.
    if recursive:
        return (source+factor*rho*source[::-1])/(1-rho[0]*rho[1]*factor**2)
    return source


def _body(spec,k):
    return -32.+(k-1)*3.45+.013*spec["id"]*k


def _flag(x,y,cx):
    return (abs(x-cx)<5.5)&(abs(y)<30)&((y<17)|(abs(x-cx)>1.25))


def _knob(spec,x,y):
    r=7.7+.05*spec["index"]
    cx=6*np.sin(spec["phase"])
    cy=-7+2*np.cos(spec["azimuth"])
    d2=(x-cx)**2+(y-cy)**2
    return cx,cy,r,d2


def _surface(spec,x,y):
    m,h,n,a,r,gap=p._surface(spec,x,y)
    cx,cy,radius,d2=_knob(spec,x,y)
    disk=d2<radius**2
    pedestal=(d2<(radius+5)**2)&~disk
    dz=np.sqrt(np.maximum(radius**2-d2,0.))
    # A metal sphere tangent to a smooth stone plinth at z=1.
    h=np.where(disk,1+radius+dz,np.where(pedestal,1,h))
    normal=tuple(np.where(disk,g,np.where(pedestal,b,q)) for g,b,q in
                zip(((x-cx)/radius,(y-cy)/radius,dz/radius),(0.,0.,1.),n))
    m=np.where(disk,4,np.where(pedestal,5,m)).astype("u1")
    gap=gap&~disk&~pedestal
    a=np.where(disk[...,None],[.86,.65,.39],np.where(pedestal[...,None],[.39,.38,.36],a))
    r=np.where(disk,.27,np.where(pedestal,.72,r))
    return m,h,normal,a,r,gap,disk,pedestal


def _sphere_hit(x,y,h,spec,light):
    cx,cy,r,d2=_knob(spec,x,y)
    z=r+1-h
    dot=(cx-x)*light[0]+(cy-y)*light[1]+z*light[2]
    return (dot>0)&(dot**2>d2+z*z-r*r)


def _shade(spec,k,x,y,options):
    m,h,n,a,r,gap,disk,pedestal=_surface(spec,x,y)
    theta=spec["azimuth"]+.12*max(0,k-16)
    main=p._unit(np.cos(theta),np.sin(theta),1.)
    tint=np.array([1.,.91,.8]) if spec["index"]%2 else np.array([.78,.88,1.])
    strength={16:.07,17:2.1,18:.56,20:4.6}.get(k,1.17)
    sky=np.array([.14,.17,.22])*(2.5 if k==18 else 1)
    low=p._brdf(n,m,a,np.full_like(r,.6),*main,gap)
    ambient=a*sky
    raw=ambient+strength*low
    rough=r if "roughness" in options else np.full_like(r,.6)
    shade=p._brdf(n,m,a,rough,*main,gap)
    key=strength*shade
    obj=_flag(x,y,_body(spec,k))
    # A plate at z=19 occludes primary rays and directional shadow rays.
    projected=_flag(x+(19-h)*main[0]/main[2],y+(19-h)*main[1]/main[2],_body(spec,k))
    blocked=_sphere_hit(x,y,h,spec,main)&~disk
    contact=blocked&pedestal
    if "contact" in options:
        key=key*(~blocked[...,None])
    if "tint" in options:
        key=key*tint
    reflected=np.zeros_like(a)
    if "fill" in options:
        patch=walls(spec,"radiosity" in options)
        for wall,em in zip((-92.,92.),patch):
            # Each wall is a finite area light. One center sample per quadrant.
            for v in (-27.,27.):
                for z in (14.,38.):
                    u=wall-x
                    dx,dy,dz=p._unit(u,v-y,z-h)
                    solid=1296*abs(dx)/(u*u+(v-y)**2+(z-h)**2)
                    irradiance=p._brdf(n,m,a,rough,dx,dy,dz,gap)
                    reflected+=irradiance*solid[...,None]*em
        if k==21:
            reflected*=1.8
    if k==16:
        ambient*=.17
        reflected*=.17
        raw=ambient+strength*low
    before=ambient+reflected
    target0=before+key
    target=before+key*(~projected[...,None]) if "shadow" in options else target0
    if "highlight" in options:
        accent=p._unit(-.37*np.cos(theta),-.37*np.sin(theta),1.)
        rim=.095*strength*p._brdf(n,m,a,rough,*accent,gap)
        rim_blocked=_sphere_hit(x,y,h,spec,accent)&~disk
        if "contact" in options:
            rim=rim*(~rim_blocked[...,None])
        flag=_flag(x+(19-h)*accent[0]/accent[2],y+(19-h)*accent[1]/accent[2],_body(spec,k))
        target0=target0+rim
        target=target+(rim*(~flag[...,None]) if "shadow" in options else rim)
        projected|=flag
        blocked|=rim_blocked
    front=np.array([.75,.034,.09]) if spec["index"]%2 else np.array([.055,.44,.85])
    plate=front*(.85+.15*np.sin(2*y[...,None]))*strength
    distance=90-h
    def display(value,w):
        if k==19:
            tr=np.exp(-.006*w[...,None])
            value=value*tr+(1-tr)*np.array([.23,.33,.51])
        return p._tone(value)
    x0=display(raw,distance)
    t0=display(target0,distance)
    d=np.where(obj,71,distance)
    frame=display(np.where(obj[...,None],plate,raw),d)
    goal=display(np.where(obj[...,None],plate,target),d)
    ids=np.where(obj,9,np.where(disk,7,np.where(gap,8,m))).astype("u1")
    return dict(x=frame,t=goal,x0=x0,t0=t0,id=ids,depth=d.astype("f"),
                material=np.where(obj,0,m).astype("u1"),obj=obj,gap=gap&~obj,
                changed=np.any(goal!=t0,axis=-1),shadow=(blocked|projected)&~obj,
                contact=contact&~obj,metal=disk&~obj,roughness=r.astype("f"))


def native(split,index,width,rows=16,k=0):
    """Complete native-resolution image as deterministic horizontal strips."""
    if width not in (1920,2560) or type(rows) is not int or not 1<=rows<=64:
        raise ValueError("native width or strip height")
    spec=p.recipe(split,index)
    height=width*9//16
    for row in range(0,height,rows):
        x,y=_view(spec,k,width,height,row,min(row+rows,height),H/height)
        yield row,_shade(spec,k,x,y,SWITCHES)


def frame(split,index,k,options=SWITCHES):
    if not set(options)<=set(SWITCHES):
        raise ValueError("unknown lighting feature")
    spec=p.recipe(split,index)
    x,y=_view(spec,k,W,H,0,H,1.)
    d=_shade(spec,k,x,y,options)
    d.update(world=np.stack([x,y],axis=-1).astype("f"),hud=np.zeros((H,W),bool))
    return d


def _motion(spec,k,frame,prev):
    x,y=frame["world"].transpose(2,0,1).astype("d")
    obj=frame["obj"]
    cx=_body(spec,k)
    prev_k=max(k-1,0)
    dx=_body(spec,prev_k)-cx
    px=np.where(obj,x+dx,x)
    c,s,tx,ty=pose(spec,prev_k)
    u=c*(px-tx)+s*(y-ty)+(W-1)/2
    v=c*(y-ty)-s*(px-tx)+(H-1)/2
    iy,ix=np.indices((H,W))
    frame["mv"]=np.stack((u-ix,v-iy),axis=-1).astype("f")
    frame["uv"]=np.stack((np.where(obj,x-cx,x),y),axis=-1).astype("f")
    inside=(u>=0)&(u<=W-1)&(v>=0)&(v<=H-1)&(k!=0)&(k!=23)
    u=np.where(inside,u,0)
    v=np.where(inside,v,0)
    i,j=np.rint(u).astype(int),np.rint(v).astype(int)
    behind=inside&~obj&_flag(x,y,_body(spec,prev_k))
    wanted=np.where(behind,9,frame["id"])
    mixed=np.zeros_like(inside)
    for a in (np.floor(u),np.ceil(u)):
        for b in (np.floor(v),np.ceil(v)):
            mixed|=prev["id"][b.astype(int),a.astype(int)]!=wanted
    old=np.where(behind[...,None],prev["x"][j,i],0.)
    frame.update(valid=inside,mixed=inside&mixed,occluded=behind,old=old)


def sequence(split,index):
    """24 rendered poses with current-to-previous reprojection and true occlusion."""
    import measure2
    spec=p.recipe(split,index)
    frames=[]
    for k in range(len(EVENTS)):
        d=frame(split,index,k)
        _motion(spec,k,d,frames[-1] if k else d)
        frames.append(d)
    out={key:np.stack([d[key] for d in frames]) for key in frames[0]}
    out["cut"]=np.isin(np.arange(len(frames)),[0,len(frames)-1])
    out["age"]=measure2.ages(out)
    return out
