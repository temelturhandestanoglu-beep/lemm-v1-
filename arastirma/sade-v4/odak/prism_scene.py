"""Prism: crossed lamp and foreground inputs. Static camera, independently moving shadow."""
import hashlib
import json
import numpy as np

SIZES = ((28,21),(32,24))
RATES = (24,36)
NETWORKS = ("wide","fine")
PHASES = (0,1)
STREAMS = ("event","wall","dark","blank")
GUIDES = ("exact","broken")
LEVELS = (0.,.25,.5,.75,1.)
WARM,MARGIN,PATCH,SAMPLES = 4,5,5,4
EPS = 1.e-10
PIN = "389808f58fadaf5e6f1abc63831c900986dc8e5309d189eb71392d4e1253b09e"


def backward(arr,motion):
    """Bilinear lookup at the current address plus the displacement in pixels."""
    t,y,x = np.indices(motion.shape[:3])
    t = np.maximum(t-1,0)
    u = (x+motion[...,0]).clip(0,arr.shape[2]-1)
    v = (y+motion[...,1]).clip(0,arr.shape[1]-1)
    a,b = u.astype(int),v.astype(int)
    more = (1,)*(arr.ndim-3)
    f,g = (u-a).reshape(*u.shape,*more),(v-b).reshape(*v.shape,*more)
    def line(j):
        return (1.-f)*arr[t,j,a]+f*arr[t,j,np.minimum(a+1,arr.shape[2]-1)]
    return (1.-g)*line(b)+g*line(np.minimum(b+1,arr.shape[1]-1))


def timeline(w,hz):
    n = hz//12
    tick = np.arange(1-WARM,8*n+1)
    # At lamp-off the small view has already stopped. The large view is
    # still moving. Neither the light nor the shadow follows the silhouette.
    end = 5*n+(-1 if w==28 else 1)
    u = np.clip(tick/end,0.,1.)
    pos = np.stack((4.75+16.5*u,10.25+.875*u),axis=1)
    pos = np.rint(pos*(w/28.)*64.)/64.
    shadow = np.clip((tick-n)/(5*n),0.,1.)
    return dict(tick=tick,pos=pos,shadow=np.rint((24.-20.*shadow)*64.)/64.,
                lamp=(tick>=3*n)&(tick<=5*n),walking=(tick>0)&(tick<=end),
                halt=tick==end+1)


def character(a,b):
    """Hooded figure, swinging coat outline, a long narrow spar and a diamond charm."""
    hood = (abs(a-.25)+.68*abs(b+1.625)<1.325)&(b<-.5)
    coat = (b>=-1.)&(b<2.5)&(abs(a+.15*b)<1.25+.34*b)
    boots = (b>=2.25)&(b<3.5)&(abs(abs(a)-1.125)<.375)
    arm = (a>.5)&(a<2.625)&(abs(b+.375-.36*a)<.36)
    body = hood|coat|boots|arm
    spar = (a>-5.)&(a<2.875)&(abs(b+.125+.25*a)<.21875)
    charm = abs(a+4.625)+.625*abs(b-2.25)<.625
    fine = (spar|charm)&~body
    return body,fine,hood,charm


def render(w,h,hz):
    if (w,h) not in SIZES or hz not in RATES:
        raise ValueError((w,h,hz))
    d = timeline(w,hz)
    t,y,x = np.indices((len(d["tick"]),h,w))
    n = hz//12
    tick = d["tick"][:,None,None]
    # The wall is static. Its upper portion is exactly flat even when the shadow moves.
    X,Y = (x+.5)*28./w,(y+.5)*28./w
    v = np.clip((Y-11.)*.5,0.,1.)
    s = np.clip((X+.375*(Y-13.)-d["shadow"][:,None,None]+1.5)/3.,0.,1.)
    shade = v*s*s*(3.-2.*s)
    lamp = d["lamp"][:,None,None,None]
    wall = (1.-.625*shade[...,None])*np.array([19.,24.,32.])
    light = (1.-.75*shade[...,None])*np.array([92.,49.,17.])
    lit = wall+lamp*light
    # Sixteen equal subpixels determine coverage. No neighbouring raster is used.
    offsets = (np.arange(SAMPLES)+.5)/SAMPLES
    dy,dx = (q.ravel() for q in np.meshgrid(offsets,offsets,indexing="ij"))
    a = (x[...,None]+dx-d["pos"][:,None,None,0:1])*28./w
    b = (y[...,None]+dy-d["pos"][:,None,None,1:2])*28./w
    body,fine,hood,charm = character(a,b)
    cover = (body|fine).mean(-1)
    face = hood&(a>.25)&(b< -1.)
    coat = np.where(face[...,None],[165.,104.,47.],[17.,36.,52.])
    detail = np.where(charm[...,None],[159.,46.,97.],[101.,142.,58.])
    pigment = (body[...,None]*coat+fine[...,None]*detail).mean(3)
    def composite(base):
        return (pigment+(1.-cover[...,None])*base)/255.
    images = dict(event=composite(lit),wall=lit/255.,dark=composite(wall),blank=wall/255.)
    # One displacement per raster point. A tie is resolved in favour of the foreground.
    velocity = -np.diff(d["pos"],axis=0,prepend=d["pos"][:1])[:,None,None,:]
    actor = (cover>=.5)[...,None]
    guides = {}
    for key in STREAMS:
        occupied = key in ("event","dark")
        exact = np.where(actor&occupied,velocity,0.)
        # Block mismatch and one-frame latency. The wall field is also disturbed
        # on the same screen blocks, even with no foreground present.
        old = np.concatenate((exact[:1],exact[:-1]))
        tile = (2*(x//4)+3*(y//3)+t)%7
        bias = np.where((tile==0)[...,None],[.75,-.5],0.)
        delayed = np.where((tile==4)[...,None],0.,np.rint(4.*old)/4.+bias)
        delayed = np.where(((tile==2)|(tile==3))[...,None],[2.,0.],delayed)
        active = (tick>0)&(tick<=6*n)
        broken = np.where(active[...,None],delayed,0.)
        guides[key] = dict(exact=exact,broken=broken)
    blocks = np.array([1.,.5,0.,1.,.25,1.,.75,1.])[(x//3+3*(y//3)+2*t)%8]
    trust = np.where((tick>0)&(tick<=6*n+1),blocks,1.)
    d.update(trust=trust,shade=shade,upper=Y<=11.,cover=cover,body=body.mean(-1),
             fine=fine.mean(-1),charm=charm.mean(-1))
    return images,guides,d


def arrays(data,path=""):
    if isinstance(data,np.ndarray):
        yield path,data
    else:
        items = sorted(data.items()) if isinstance(data,dict) else enumerate(data)
        for k,v in items:
            yield from arrays(v,path+"/"+str(k))


def freeze(data):
    for _,z in arrays(data):
        z.flags.writeable = False
    return data


def inputs(w,h,hz):
    images,guides,d = render(w,h,hz)
    return freeze((images,guides,d["trust"]))


def layers(w,h,hz):
    images,guides,d = render(w,h,hz)
    t,y,x = np.indices(d["cover"].shape)
    n = hz//12
    tick = d["tick"][:,None,None]
    core = (t>=WARM)&(x>=MARGIN)&(x<w-MARGIN)&(y>=MARGIN)&(y<h-MARGIN)
    fg = d["cover"]>0.
    near = np.logical_or.reduce([np.roll(fg,k,j) for j in (1,2) for k in (-1,1)])
    clear = core&~fg
    flat = clear&d["upper"]
    covered = core&fg
    reveal = clear&np.roll(fg,1,axis=0)
    hide = covered&~np.roll(fg,1,axis=0)
    shade = clear&(d["shade"]!=np.roll(d["shade"],1,axis=0))
    rise,fall = core&(tick==3*n),core&(tick==5*n+1)
    c = d["trust"]
    final = core&(tick>6*n+1)
    recent = np.logical_or.reduce([np.roll(fg,j,axis=0) for j in (1,2,3)])
    z = dict(all=core,valid=core,clear=clear,covered=covered,flat=flat,
             body=core&(d["body"]>0.),fine=core&(d["fine"]>0.),charm=core&(d["charm"]>0.),
             thin=covered&(d["cover"]<=.25),border=covered&(d["cover"]<1.),
             reveal=reveal,hide=hide,flat_reveal=reveal&flat,
             fine_reveal=reveal&(np.roll(d["fine"],1,axis=0)>0.),
             flat_trail=flat&recent&~near,near=clear&near,shadow=shade,
             motion=core&d["walking"][:,None,None],halt=core&d["halt"][:,None,None],
             final=final,final_wall=final&clear,last=core&(t==len(t)-1),
             lit=core&d["lamp"][:,None,None],after=core&(tick>5*n),rise=rise,fall=fall,
             missing=core&(c==0.),partial=core&(c>0.)&(c<1.),full=core&(c==1.))
    wrong = (guides["event"]["broken"]!=guides["event"]["exact"]).any(-1)
    z["full_wrong"] = z["full"]&wrong
    z["full_wrong_wall"] = z["full_wrong"]&clear
    # A world point on the stationary wall has constant screen coordinates.
    triple = reveal&np.roll(clear,-1,axis=0)&np.roll(clear,-2,axis=0)&(t+2<len(t))
    for j in range(3):
        z["open"+str(j)] = np.roll(triple,j,axis=0)
        z["rise"+str(j)] = np.roll(rise,j,axis=0)
        z["fall"+str(j)] = np.roll(fall,j,axis=0)
        z["reopen"+str(j)] = np.roll(triple&flat&rise,j,axis=0)
    by = {}
    for key,mv in guides["event"].items():
        mass = backward(d["cover"],mv)
        other = clear&(mass>0.)
        by[key] = dict(other=other,same=clear&~other,full_other=other&(c==1.),
                       partial_other=other&(c>0.)&(c<1.),flat_other=other&flat,
                       entirely_other=clear&(mass==1.),full_entirely_other=clear&(mass==1.)&(c==1.))
    return freeze((images,guides,z,by,d))


def check():
    digest = hashlib.sha256()
    total = dict(cases=0,frames=0,pixels=0,counts={},by_guide={g:{} for g in GUIDES})
    for w,h in SIZES:
        for hz in RATES:
            data = layers(w,h,hz)
            _,_,z,b,_ = data
            repeat = len(PHASES)*len(NETWORKS)
            cases = repeat*len(GUIDES)
            total["cases"] += cases
            total["frames"] += len(z["all"])*cases
            total["pixels"] += len(z["all"])*w*h*cases
            digest.update(np.array([w,h,hz],dtype="<i4").tobytes())
            for key,v in arrays(data):
                digest.update(key.encode()+b"\0"+np.array(v.shape,dtype="<i4").tobytes())
                digest.update(v.astype({"b":"u1","i":"<i8","f":"<f8"}[v.dtype.kind],copy=False).tobytes())
            for target,source,mult in [(total["counts"],z,cases)]+[
                    (total["by_guide"][k],b[k],repeat) for k in GUIDES]:
                for k,v in source.items():
                    target[k] = target.get(k,0)+int(v.sum())*mult
    return dict(sha256=digest.hexdigest(),**total)


if __name__=="__main__":
    data = check()
    print(json.dumps(data,indent=2))
    if data["sha256"]!=PIN:
        raise RuntimeError("Prism özet uyuşmazlığı")
