"""Ridge. Two independently lit views with parallax, braking and an abrupt cut. No models."""
import hashlib
import json
import numpy as np

SIZES = ((32,20),(48,30))
RATES = (32,48)
NETWORKS = ("wide","fine")
PHASES = (0,1)
STREAMS = ("event","wall")
GUIDES = ("exact","broken")
LEVELS = (0.,.125,.5,.875,1.)
WARM,MARGIN,PATCH = 4,5,5
PIN = "acc8a5b0c3566c3f1ebedcce2712c50a78426cf628a8d30ed57439ae6708d928"


def difference(a):
    return np.diff(a,axis=0,prepend=a[:1])


def backward(arr,motion):
    """Bilinear lookup of a previous raster. Cut validity is a separate mask."""
    t,y,x = np.indices(motion.shape[:3])
    u = (x+motion[...,0]).clip(0,arr.shape[2]-1)
    v = (y+motion[...,1]).clip(0,arr.shape[1]-1)
    a,b = u.astype(int),v.astype(int)
    t = np.maximum(0,t-1)
    more = (1,)*(arr.ndim-3)
    fx = (u-a).reshape(*u.shape,*more)
    fy = (v-b).reshape(*v.shape,*more)
    def line(j):
        return (1.-fx)*arr[t,j,a]+fx*arr[t,j,np.minimum(a+1,arr.shape[2]-1)]
    return (1.-fy)*line(b)+fy*line(np.minimum(b+1,arr.shape[1]-1))


def stencil(x,y,shot):
    """Perforated strip. x,y are coordinates on the moving plane in reference pixels."""
    u = x-np.where(shot,8.5,22.)+np.where(shot,-.32,.27)*(y-10.)
    v = y+np.where(shot,.23,-.18)*u
    band = (abs(u)<5.25)&(abs(v-10.)<11.5)
    # Alternating rows of skew diamonds and narrow square slots leave thin webs.
    row = np.floor(v/3.8)
    a = abs((u+1.7*(row%2)+1.7)%3.4-1.7)
    b = abs(v%3.8-1.9)
    hole = (abs(u)<4.45)&np.where(shot,(a+.82*b<1.43),(a<1.26)&(b<1.48))
    return band&~hole,band&hole,band&(abs(u)>4.5)


def motion(hz,scale,t):
    span = 3*hz//8
    cut = WARM+span
    shot = t>=cut
    # Both shots brake over a quarter-second. The first moving sample is at
    # tick one. Tick zero of the second shot is an explicit cut, with no match.
    tick = np.where(shot,t-cut,np.maximum(t-WARM+1,0))
    n = hz//4
    u = np.minimum(tick/n,1.)[:,None]
    cam = np.where(shot[:,None],[-1.625,.75],[1.875,-.625])*scale*(2.-u)*u
    slide = np.where(shot[:,None],[8.25,-1.5],[-8.5,1.25])*scale*u
    near,far = np.where(shot,1.5,2.),np.where(shot,4.5,5.)
    # Quantise plane registration only, to 1/64 of a source pixel.
    wall_pos = np.rint(cam*64.)/64.
    strip_pos = np.rint((cam*(far/near)[:,None]-slide)*64.)/64.
    return dict(shot=shot,tick=tick,camera=cam,slide=slide,near=near,far=far,
                wall_pos=wall_pos,strip_pos=strip_pos)


def render(w,h,hz):
    if (w,h) not in SIZES or hz not in RATES:
        raise ValueError((w,h,hz))
    scale = w/32.
    t,y,x = np.indices((WARM+3*hz//4,h,w))
    d = motion(hz,scale,t[:,0,0])
    shot = d["shot"][:,None,None]
    tick = d["tick"][:,None,None]
    cut = t==WARM+3*hz//8
    def plane(pos):
        return (x+.5+pos[:,None,None,0])/scale,(y+.5+pos[:,None,None,1])/scale
    X,Y = plane(d["wall_pos"])
    A,B = plane(d["strip_pos"])
    plate,holes,rim = stencil(A,B,shot)
    # Different static wall materials on either side of the cut.
    p = np.where(shot,Y+.375*X,X-.25*Y)
    q = np.where(shot,X-.25*Y,Y+.125*X)
    ridges = (p%4.125)<.85
    seam = ((q+.75*np.floor(p/4.125))%6.25)<.72
    chips = ((13*np.floor(2.*p)+11*np.floor(q)+np.floor(q)*np.floor(p))%17)<3
    stone = np.where(shot[...,None],[44,34,29],[21,28,39])
    stone = np.where(ridges[...,None],[104,87,59],stone)
    stone = np.where(chips[...,None],[29,70,86],stone)
    stone = np.where(seam[...,None],[9,12,18],stone)
    # Flash with a hard advancing boundary. A final light switch follows the stop.
    u = np.minimum(tick*4./hz,1.)
    lit = ((p+q*.5+13.*u)%21.)<8.
    pulse = np.where(tick<=hz//4,np.where(shot,1,2),np.where(shot,2,1))
    tint = np.where(lit,pulse,0)
    lamp = np.array([[0,0,0],[96,29,6],[7,35,119]])[tint]
    wall = stone+lamp
    strip = np.where(rim[...,None],[167,169,145],[13,16,20])
    lacquer = ((A+2.*B)%7.)<1.125
    strip = np.where(lacquer[...,None],np.where(shot[...,None],[195,52,15],[26,131,172]),strip)
    images = {"event":np.where(plate[...,None],strip,wall)/255.,"wall":wall/255.}
    wall_mv = difference(d["wall_pos"])[:,None,None,:]
    mesh_mv = difference(d["strip_pos"])[:,None,None,:]
    guides = {}
    for key,mask in (("event",plate),("wall",np.zeros_like(plate))):
        exact = np.where(cut[...,None],0.,np.where(mask[...,None],mesh_mv,wall_mv))
        old = np.concatenate((exact[:1],exact[:-1]))
        erased = ((x//3-y//4+t)%6==0) | cut
        broken = np.where(erased[...,None],0.,np.rint(2.*old)/2.)
        guides[key] = dict(exact=exact,broken=broken)
    levels = np.array([1.,1.,.875,1.,0.,.5,1.,.125])
    panel = levels[(2*(x//4)+y//3+3*t)%8]
    active = (t>=WARM)&(tick<=hz//4+1)
    trust = np.where(cut,0.,np.where(active,panel,1.))
    d.update(owner=plate,aperture=holes,rim=rim,stone=stone,ridges=ridges,seam=seam,
             tint=tint,depth=np.where(plate,d["near"][:,None,None],d["far"][:,None,None]),
             trust=trust,cut=cut)
    return images,guides,d


def freeze(items):
    for _,v in arrays(items):
        v.flags.writeable = False
    return items


def inputs(w,h,hz):
    """Return only the two raster sequences, vector maps and common confidence."""
    images,guides,d = render(w,h,hz)
    return freeze((images,guides,d["trust"]))


def layers(w,h,hz):
    """Fern-style evaluator interface with physical and sampled visibility kept separate."""
    images,guides,d = render(w,h,hz)
    t,y,x = np.indices(d["owner"].shape)
    core = (t>=WARM)&(x>=MARGIN)&(x<w-MARGIN)&(y>=MARGIN)&(y<h-MARGIN)
    valid = core&~d["cut"]
    cut = WARM+3*hz//8
    scale = w/32.
    tick = d["tick"][:,None,None]
    shot = d["shot"][:,None,None]
    owner = d["owner"]
    clear,covered = core&~owner,core&owner
    # Compare the exact same wall point on the moving plane at a different time.
    def behind(dt):
        delta = d["wall_pos"]-np.roll(d["wall_pos"]-d["strip_pos"],-dt,axis=0)
        a,b = (delta[:,None,None,j] for j in (0,1))
        return stencil((x+.5+a)/scale,(y+.5+b)/scale,shot)[0]
    past = behind(-1)
    reveal,hide = valid&~owner&past,valid&owner&~past
    edge = np.zeros_like(owner)
    thin = np.zeros_like(owner)
    for j in (1,2):
        a,b = np.roll(owner,1,j),np.roll(owner,-1,j)
        edge |= (a!=owner)|(b!=owner)
        thin |= owner&~a&~b
    c = d["trust"]
    # The first zero-speed frame also changes the lamp. Exact registration is
    # unchanged there, even with fractional positions on the preceding frame.
    halt = core&(tick==hz//4+1)
    switched = halt&(d["tint"]!=np.roll(d["tint"],1,axis=0))
    final = core&(tick>hz//4+1)
    zones = dict(all=core,valid=valid,clear=clear,covered=covered,thin=core&thin,
                 border=core&edge,track=clear&d["ridges"],groove=clear&d["seam"],
                 aperture=core&d["aperture"],rim=covered&d["rim"],reveal=reveal,hide=hide,
                 motion=valid&(tick>=1)&(tick<=hz//4),brake=valid&(tick>hz//8)&(tick<=hz//4),
                 halt=halt,illumination=switched&clear,stable_halt=halt&clear&~switched,
                 final=final,final_wall=final&clear,last=core&(t==len(t)-1),cut=core&d["cut"],
                 cut1=core&(t==cut+1),cut2=core&(t==cut+2),post=core&shot,
                 missing=core&(c==0.),partial=core&(c>0.)&(c<1.),full=core&(c==1.))
    # Follow wall points, not foreground. For each point the nearest raster
    # sample must remain inside and clear too, without crossing the cut.
    tt,yy,xx = np.where(reveal)
    world = np.column_stack((xx,yy))+d["wall_pos"][tt]
    ok = np.ones(len(tt),bool)
    for j in (1,2):
        nxt = tt+j
        a,b = np.floor(world-d["wall_pos"][nxt]+.5).astype(int).T
        ok &= (d["shot"][tt]==d["shot"][nxt]) & ~behind(j)[tt,yy,xx] & clear[nxt,b,a]
    for j in range(3):
        k = tt[ok]+j
        a,b = np.floor(world[ok]-d["wall_pos"][k]+.5).astype(int).T
        mask = np.zeros_like(core)
        mask[k,b,a] = True
        zones["open"+str(j)] = mask
    groups = {}
    for key,mv in guides["event"].items():
        prev = backward(owner.astype(float),mv)
        mass = np.where(owner,1.-prev,prev)
        other = valid&(mass>0.)
        groups[key] = dict(other=other,same=valid&~other,mixed=other&(mass<1.),
                           entirely_other=valid&(mass==1.),other_wall=other&clear,
                           other_thin=other&thin,full_other=other&(c==1.),
                           partial_other=other&(c>0.)&(c<1.))
    return freeze((images,guides,zones,groups,d))


def arrays(obj,path=""):
    if isinstance(obj,np.ndarray):
        yield path,obj
    else:
        items = sorted(obj.items()) if isinstance(obj,dict) else enumerate(obj)
        for key,value in items:
            yield from arrays(value,path+"/"+str(key))


def check():
    digest = hashlib.sha256()
    counts = {}
    by_guide = {k:{} for k in GUIDES}
    frames = pixels = cases = 0
    for w,h in SIZES:
        for hz in RATES:
            data = layers(w,h,hz)
            _,_,zones,groups,_ = data
            n = len(zones["all"])
            repeat = len(NETWORKS)*len(PHASES)
            cases += repeat*len(GUIDES)
            frames += n*repeat*len(GUIDES)
            pixels += n*w*h*repeat*len(GUIDES)
            digest.update(np.array([w,h,hz],dtype="<i4").tobytes())
            for key,v in arrays(data):
                digest.update(key.encode()+b"\0"+np.array(v.shape,dtype="<i4").tobytes())
                digest.update(v.astype({"b":"u1","i":"<i8","f":"<f8"}[v.dtype.kind],copy=False).tobytes())
            for name,mask in zones.items():
                counts[name] = counts.get(name,0)+int(mask.sum())*repeat*len(GUIDES)
            for guide,masks in groups.items():
                row = by_guide[guide]
                for name,mask in masks.items():
                    row[name] = row.get(name,0)+int(mask.sum())*repeat
    return dict(sha256=digest.hexdigest(),cases=cases,frames=frames,pixels=pixels,
                counts=counts,by_guide=by_guide)


if __name__=="__main__":
    detail = check()
    print(json.dumps(detail,indent=2))
    if detail["sha256"] != PIN:
        raise RuntimeError("Ridge içerik özeti değişti")
