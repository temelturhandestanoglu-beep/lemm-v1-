"""Frozen synthetic glint crossing, with paired light and silhouette controls.

Pure geometry and RGB inputs. No display model, external assets or mutable RNG.
"""
import hashlib
import numpy as np

SIZES = ((30, 20), (45, 30))
RATES = (40, 64)
GUIDES = ("dominant", "broken")
NETWORKS = ("wide", "fine")
PHASES = (0, 1)
STREAMS = ("event", "light", "character", "blank")
PAIRS = {"lit": ("event", "light"), "dark": ("character", "blank"),
         "empty": ("event", "blank")}
WARM, MARGIN, PATCH = 4, 5, 5
SAMPLES = 6
EPS = 1.e-10
PIN = "b08edf2421673e17fb8e8c8a96b0607af8335a9ddcb9d554bdbf8762732d38fe"


def path(rate):
    """Positions in low-resolution world units and events on absolute frame indices."""
    if rate not in RATES:
        raise ValueError("Unsupported glint rate")
    tick = np.arange(1-WARM, 7*rate//8+1)
    t = np.maximum(tick, 0)/rate
    # Quadratic camera easing, strictly decreasing speed until 1/2 second.
    r = np.minimum(t*2., 1.)
    camera = (r*(2.-r))[:,None]*np.array([3.6, -1.25])
    # The silhouette passes the camera and comes to rest 1/8 s later.
    coast = np.minimum(t, .5)
    stop = np.clip((t-.5)*8., 0., 1.)
    fraction = (coast+stop*(2.-stop)/16.)/(9./16.)
    actor = np.array([-6.25, 8.25])+fraction[:,None]*np.array([33.25, -1.2])
    stages = dict(all=tick > 0, motion=(tick > 0) & (tick <= rate//2),
                  brake=(tick > 3*rate//8) & (tick <= rate//2),
                  halt=tick == rate//2+1, camera_stop=tick > rate//2,
                  settling=(tick > rate//2) & (tick <= 5*rate//8),
                  final=tick > 5*rate//8, last=tick == 7*rate//8)
    return t, camera, actor, stages


def wall(u,v):
    # Continuous dark, tiled material. Integer lattice, cubic interpolation.
    x,y = .81*u+.17*v, .92*v-.24*u
    i,j = np.floor(x),np.floor(y)
    r,s = x-i,y-j
    r,s = r*r*(3.-2.*r),s*s*(3.-2.*s)
    def lattice(a,b):
        return ((29.*a+41.*b+17.*a*b+9.*a*a+5.*b*b)%97.)/96.
    def line(b):
        return (1.-r)*lattice(i,b)+r*lattice(i+1.,b)
    detail = (1.-s)*line(j)+s*line(j+1.)
    joint = np.maximum(0.,1.-abs((u+.16*v+3.2)%6.4-3.2)*3.)
    g = 18.+7.5*detail-4.*joint+.09*v
    return np.stack((g-1.+2.*detail,g+1.2,g+2.8-2.*joint),-1)/255.


def light(u,v,t):
    """Light incident on the wall. No material motion is inferred from its sweep."""
    t = t[:,None,None]
    q = np.clip(2.*(t-.125),0.,1.)
    x,y = u-(20.8-8.3*q),v-(7.1+1.65*q)
    def window(z):
        a = np.maximum(0.,1.-z*z)
        return a*a
    halo = window((x+.23*y)/6.4)*window((y-.18*x)/4.15)
    core = window((x-.67*y)/1.20)*window((y+.23*x)/3.5)
    flare = window((x+.21*y)/5.0)*window((y+.11*x)/.69)
    profile = .42*halo+.37*core+.21*flare
    warm = window((t-.325)/.2)
    cool = window((t-.475)/.15)
    # Explicit endpoint gates prevent infinitesimal tails at decimal boundaries.
    warm *= (t > .125) & (t < .525)
    cool *= (t > .325) & (t < .625)
    return profile[...,None]*(warm[...,None]*[184.,75.,19.]+cool[...,None]*[17.,122.,183.])/255.


def silhouette(x,y,scale):
    """Integrate a rigid head, profile, coat and seven tapered locks on a 6x6 grid."""
    offsets = ((np.arange(SAMPLES)+.5)/SAMPLES-.5)/scale
    alpha = np.empty(x.shape)
    locks = np.empty(x.shape)
    pigment = np.empty(x.shape+(3,))
    # Start y, end y, length, bend and root half-width in world coordinates.
    strands = ((-2.7,-3.75,5.65,-2.6,.35),(-2.55,-2.05,8.4,-2.55,.28),
               (-1.8,-1.3,7.35,.85,.39),(-1.1,.3,9.0,-1.7,.24),
               (-.86,.92,6.45,1.85,.32),(-.2,2.83,8.85,-.94,.28),
               (.13,3.53,5.8,1.32,.26))
    for start in range(0,len(x),6):
        rows = slice(start,start+6)
        a = x[rows,...,None,None]+offsets
        b = y[rows,...,None,None]+offsets[:,None]
        head = ((a/2.65)**2+((b+1.02)/3.17)**2 < 1.)
        jaw = (a > -.58) & (a < 2.16-.27*b) & (b > -.56) & (b < 2.37)
        nose = (a > 1.94) & (a < 3.06-abs(b+.29)*.84) & (b < -.08)
        neck = (abs(a+.41) < 1.19) & (b > .8) & (b < 4.85)
        shoulders = ((abs(a+.32) < 4.7) & (b >= 3.17+.17*(a+.32)**2))
        body = head | jaw | nose | neck | shoulders
        curl = np.zeros_like(body)
        for y0,y1,length,bend,half in strands:
            f = (-a-1.13)/length
            centre = y0+(y1-y0)*f+bend*f*(1.-f)
            radius = half*(1.-.84*f)
            curl |= (f >= 0.) & (f < 1.) & (abs(b-centre) <= radius)
        # Disjoint areas. A lock laid over the head does not count twice.
        hair = (curl & ~body).mean((-2,-1))
        coat = (shoulders & body).mean((-2,-1))
        face = (body & ~shoulders).mean((-2,-1))
        alpha[rows] = (body | curl).mean((-2,-1))
        locks[rows] = hair
        pigment[rows] = (face[...,None]*[11.,8.,12.]+coat[...,None]*[6.,9.,13.]
                          +hair[...,None]*[4.,3.,7.])/255.
    return alpha,locks,pigment


def vectors(camera,actor,alpha,scale):
    # The screen displacement maps the current sample back to the preceding frame.
    positions = np.stack((camera,camera-actor),axis=1)
    delta = scale*np.diff(positions,axis=0,prepend=positions[:1])
    solid = alpha >= .5
    motion = delta[np.arange(len(alpha))[:,None,None],solid.astype(int)]
    # A stale, half-pixel-quantised vector field with missing boundaries/tiles.
    stale = np.concatenate((np.zeros_like(motion[:1]), motion[:-1]))
    edge = (alpha > 0.) & (alpha < 1.)
    edge[:,1:] |= solid[:,1:] != solid[:,:-1]
    edge[:,:-1] |= solid[:,:-1] != solid[:,1:]
    edge[:,:,1:] |= solid[:,:,1:] != solid[:,:,:-1]
    edge[:,:,:-1] |= solid[:,:,:-1] != solid[:,:,1:]
    y,x = np.indices(alpha.shape[1:])
    hole = ((2*(x//4)+y//3)%7 == 2)
    broken = np.where((edge | hole)[...,None],0.,np.rint(2.*stale)*.5)
    return dict(dominant=motion,broken=broken)


def masks(alpha,hair,flash,stages):
    y,x = np.indices(alpha.shape[1:])
    core = ((x >= MARGIN) & (x < alpha.shape[2]-MARGIN) &
            (y >= MARGIN) & (y < alpha.shape[1]-MARGIN))
    regions = {k:when[:,None,None] & core for k,when in stages.items()}
    active = regions["all"]
    hit = alpha > 0.
    partial = hit & (alpha < 1.)
    illuminated = flash.max(-1)*255. > 1.
    through = (1.-alpha)*flash.max(-1)*255. > 1.
    clear = active & ~hit
    reveal = np.zeros_like(hit)
    reveal[1:] = hit[:-1] & clear[1:]
    source = np.zeros_like(hit)
    source[:-2] = reveal[:-2] & clear[1:-1] & clear[2:]
    regions.update(clear=clear,reveal=reveal,covered=active & hit,
                   partial=active & partial, strands=active & (hair > 0.),
                   glow=active & illuminated, overlap=active & illuminated & hit,
                   glint_edge=active & illuminated & partial,
                   glint_hair=active & through & (hair > 0.),
                   obscured=active & illuminated & (alpha == 1.),
                   final_wall=regions["final"] & ~hit,
                   final_character=regions["final"] & hit)
    for age in range(3):
        # These masks follow one fixed screen coordinate, not a moving surface.
        for root,accept in (("open",source),("lit_open",source & illuminated)):
            shifted = np.zeros_like(source)
            shifted[age:] = accept[:len(accept)-age]
            regions[root+str(age)] = shifted
    return regions


def layers(width,height,rate):
    """Return four scenes, per-scene guides, common scoring masks and diagnostic arrays."""
    if (width,height) not in SIZES:
        raise ValueError("Unsupported glint size")
    t,cam,actor,stages = path(rate)
    scale = width/30.
    y,x = np.indices((height,width))
    u = (x+.5)/scale+cam[:,0,None,None]
    v = (y+.5)/scale+cam[:,1,None,None]
    base = wall(u,v)
    flash = light(u,v,t)
    alpha,hair,ink = silhouette(u-actor[:,0,None,None],v-actor[:,1,None,None],scale)
    trans = (1.-alpha)[...,None]
    dark = ink+trans*base
    images = dict(event=dark+trans*flash,light=base+flash,character=dark,blank=base)
    foreground = vectors(cam,actor,alpha,scale)
    background = vectors(cam,actor,np.zeros_like(alpha),scale)
    guides = dict(event=foreground,light=background,character=foreground,blank=background)
    zones = masks(alpha,hair,flash,stages)
    details = dict(alpha=alpha,hair=hair,flash=flash,camera=cam,actor=actor)
    # Deliberate sharing of identical guidance between light-on/off pairs.
    for group in (images,foreground,background,zones,details):
        for field in group.values():
            field.flags.writeable = False
    return images,guides,zones,details


def draw(width,height,rate,pair="lit"):
    images,guides,zones,_ = layers(width,height,rate)
    a,b = PAIRS[pair]
    return images[a],images[b],guides[a],guides[b],zones


def check():
    digest = hashlib.sha256()
    cases = frames = pixels = 0
    counts = {}
    def add(name,array,kind):
        digest.update((name+":"+repr(array.shape)+"\n").encode("ascii"))
        digest.update(np.ascontiguousarray(array,dtype=kind))
    repeat = len(NETWORKS)*len(PHASES)*len(GUIDES)
    for w,h in SIZES:
        for rate in RATES:
            images,guides,zones,details = layers(w,h,rate)
            add("geometry",np.asarray([w,h,rate,WARM,MARGIN,PATCH,SAMPLES]),"<i4")
            for name in STREAMS:
                add(name,images[name],"<f8")
                for variant in GUIDES:
                    add(name+"/"+variant,guides[name][variant],"<f8")
            for name,field in zones.items():
                add(name,field,"u1")
                counts[name] = counts.get(name,0)+int(field.sum())*repeat
            for name,field in details.items():
                add(name,field,"<f8")
            cases += repeat
            frames += len(images["event"])*repeat
            pixels += h*w*len(images["event"])*repeat
    summary = dict(sha256=digest.hexdigest(),cases=cases,frames=frames,pixels=pixels,counts=counts)
    if summary["sha256"] != PIN:
        raise ValueError("Glint geometry or input content has changed")
    return summary


if __name__ == "__main__":
    print(check())
