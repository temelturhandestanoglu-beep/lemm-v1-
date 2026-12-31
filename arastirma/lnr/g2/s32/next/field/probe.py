"""Analytic orthographic relief renderer. All dimensions are world units."""
import numpy as np

SIDE=88
KINDS=("cue","decoy","hidden")
FAMILIES={
    "train":("flute","scallop","crimp","herringbone","lattice","waist","stepshell","stitch"),
    "dev":("screw","fold","cusp","pillow","gather","braid","bellows","wing"),
    "exam":("petal","crest","cascade","diaphragm","barley","pleat","rosette","sail"),
}
MATERIALS=("skin","hair","cloth","metal","stone","leaf")
MASK=np.zeros((SIDE,SIDE),bool)
MASK[32:56,32:56]=True
MASK.setflags(write=False)


def recipe(split,index):
    if split not in FAMILIES or type(index) is not int or not 0<=index<8:
        raise ValueError("unknown family")
    k=8*list(FAMILIES).index(split)+index
    return dict(split=split,index=index,family=FAMILIES[split][index],id=k,
                azimuth=.13+.257*k,seed=771023+283*k,phase=.077+.67*k,
                lamp_z=12.+.22*k,offset=k%6)


def relief(name,u,v):
    """Independent profiles on the panel's physical XY domain."""
    c,s=np.cos,np.sin
    r=np.hypot(u,v)
    if name=="flute":return c(5*u)*(.8-.3*v*v)
    if name=="scallop":return s(5*v+3*u*u)
    if name=="crimp":return np.abs(s(4*u+1.5*v))*c(2*v)
    if name=="herringbone":return s(6*v-3*abs(u))
    if name=="lattice":return np.maximum(c(4*u),s(5*v))
    if name=="waist":return c(3*u/(.6+v*v))
    if name=="stepshell":return np.tanh(3*s(3*r+v))
    if name=="stitch":return s(5*u)*s(4*v)
    if name=="screw":return s(6*v+3*s(2*u))
    if name=="fold":return np.minimum(.8,np.abs(v-1.5*u*u))
    if name=="cusp":return s(4*np.cbrt(u*u+v*v*v*v+.01))
    if name=="pillow":return np.exp(-2*(u**4+v**4))
    if name=="gather":return s(5*u*(1+.5*v))
    if name=="braid":return c(4*v+2*c(4*u))*s(3*u)
    if name=="bellows":return np.tanh(2*s(4*v))*np.exp(-u*u)
    if name=="wing":return s(5*r)*v
    if name=="petal":return c(3*u+v)*c(2*u-4*v)*np.exp(-r*r)
    if name=="crest":return np.minimum(s(2*u+3*v),c(4*v-u))
    if name=="cascade":return np.tanh(2*c(3*u+v))*s(3*v)
    if name=="diaphragm":return c(4*np.maximum(np.abs(u),np.abs(v)))
    if name=="barley":return s(6*u-2*v)*np.maximum(0.,c(4*v))
    if name=="pleat":return np.abs(s(4*v+u*u)*s(2*u+v*v))
    if name=="rosette":return s(3*u+2*v)+.4*c(3*v-u)
    if name=="sail":return np.tanh(3*(u+v-.6*u*v))
    raise ValueError(name)


def _unit(x,y,z):
    d=np.sqrt(x*x+y*y+z*z)
    return x/d,y/d,z/d


def _surface(spec,x,y):
    p=spec["phase"]
    m=((np.floor((x+12)/8)+3*np.floor((y+12)/12)+spec["offset"])%6+1).astype("u1")
    u=((x+12)%8-4)/4
    v=((y+12)%12-6)/6
    def z(a,b):
        return .59*relief(spec["family"],a,b)+.14*np.cos(3*a-b+p)
    h=z(u,v)
    eye=(abs(abs(u)-.38)<.19)&(abs(v+.23)<.098)
    lip=(abs(u)<.34)&(abs(v-.38+.084*np.cos(5*u))<.086)
    thread=np.sin(14*u+1.2*np.sin(3*v)+p)
    yarn=np.cos(12*u)*np.sin(13*v+p)
    pit=np.exp(-55*(v-.29*np.cos(4*u+p))**2)
    vein=np.cos(18*v+3*np.abs(u)+p)
    holes=((m==2)&(thread<-.58))|((m==6)&(vein<-.64)&(abs(u)>.2))
    h=h+np.choose(m-1,[0.,.08*thread,.08*yarn,0.,-.35*pit,.06*vein])
    h=np.where(holes,-.95,h)
    dx=(z(u+.002,v)-z(u-.002,v))/.016
    dy=(z(u,v+.002)-z(u,v-.002))/.024
    dy+=np.where(m==5,38.5*pit*(v-.29*np.cos(4*u+p)),0.)
    normals=_unit(-dx,-dy,1.)
    base=np.array([[.74,.36,.23],[.19,.088,.036],[.21,.39,.75],
                   [.76,.70,.55],[.47,.44,.4],[.18,.56,.12]])[m-1]
    shade=np.choose(m-1,[np.where(eye,.16,np.where(lip,.57,.91+.08*np.cos(p))),
                       .8+.16*thread,.86+.115*yarn,.8+.04*np.sin(4*u),.88-.21*pit,.86+.09*vein])
    albedo=np.where(holes[...,None],.052,base*shade[...,None])
    rough=np.choose(m-1,[.55,.48,.73,.35+.13*np.cos(3*v+p),.82,.52])
    return m,h,normals,albedo,rough,holes


def _brdf(normals,m,albedo,rough,lx,ly,lz,holes):
    # Isotropic GGX, separable Smith G and Schlick Fresnel on a diffuse substrate.
    nx,ny,nz=normals
    nl=np.maximum(nx*lx+ny*ly+nz*lz,0)
    hx,hy,hz=_unit(lx,ly,lz+1)
    nh=np.clip(nx*hx+ny*hy+nz*hz,0,1)
    a2=rough**4
    D=a2/(np.pi*(1+(a2-1)*nh**2)**2)
    def g(c):
        return 2*c/(c+np.sqrt(a2+(1-a2)*c*c))
    metal=(m==4)&~holes
    f0=np.where(metal[...,None],albedo,.04)
    F=f0+(1-f0)*np.asarray((1-hz)**5)[...,None]
    diffuse=(~metal)[...,None]*albedo*(1-F)/np.pi
    return diffuse*nl[...,None]+F*(D*g(nl)*g(nz)/(4*nz))[...,None]


def _tone(v):
    return (v/(1+v)).astype("f")


def _base(spec,x,y):
    info=_surface(spec,x,y)
    m,h,n,a,r,gaps=info
    az=spec["azimuth"]
    direction=_unit(.76*np.cos(az),.76*np.sin(az),1.)
    sun=_brdf(n,m,a,r,*direction,gaps)
    sky=a*(.1+.09*n[2][...,None])
    ideal=sky+sun*1.12
    return info,ideal


def _panels(spec,x,y,info):
    m,h,n,a,r,gaps=info
    # Symmetric 2x2 area quadrature for two double-sided 10 by 32 softboxes.
    fill=np.zeros_like(a)
    for cx in (-19.,19.):
        for dx in (-5/np.sqrt(3),5/np.sqrt(3)):
            for cy in (-16/np.sqrt(3),16/np.sqrt(3)):
                u,v,w=cx+dx-x,cy-y,spec["lamp_z"]-h
                lx,ly,lz=_unit(u,v,w)
                f=_brdf(n,m,a,r,lx,ly,lz,gaps)
                fill+=f*(80*lz/(u*u+v*v+w*w))[...,None]
    return fill


def _lights(spec):
    colors=np.array([[1.,1.,1.],[1.,.52,.23],[.32,.69,1.],[.45,1.,.48]])
    k=spec["id"]
    return np.array([.12*colors[(k+2)%4],2.9*colors[k%4]])[::1 if k%3 else -1]


def _render(spec,x,y,kind):
    if kind not in KINDS:
        raise ValueError("unknown pair")
    info,key=_base(spec,x,y)
    m=info[0]
    fill=_panels(spec,x,y,info)
    panel=(abs(x)>=14)&(abs(x)<24)&(abs(y)<16)
    louver=panel&(((y+16)%4)<1)
    source=_lights(spec)
    inputs,targets=[],[]
    for em in source:
        # A closed back removes receiver-side emission, a closed front hides it from camera.
        front=em if kind!="hidden" else np.array([.24,.24,.24])
        back=em if kind!="decoy" else np.zeros(3)
        visible=np.where((louver&(kind=="decoy"))[...,None],.008,front)
        inputs.append(_tone(np.where(panel[...,None],visible,key)))
        targets.append(_tone(np.where(panel[...,None],visible,key+back*fill)))
    return dict(x=np.stack(inputs),t=np.stack(targets),mat=np.stack([m,m]),
                emitter=panel,depth=spec["lamp_z"]-info[1],gap=info[-1])


def pair(split,index,kind):
    spec=recipe(split,index)
    y,x=np.indices((SIDE,SIDE),dtype="d")-(SIDE-1)*.5
    result=_render(spec,x,y,kind)
    result["mask"]=MASK.copy()
    return result
