"""Canopy. Frozen RGB inputs, motion fields and scoring masks. No image algorithm."""
import hashlib
import json
import numpy as np

SIZES = ((36,24),(45,30))
RATES = (30,45)
PHASES = (0,1)
NETWORKS = ("wide","fine")
STREAMS = ("event","hue","wall")
GUIDES = ("exact","broken")
LEVELS = (0.,.25,.5,.75,1.)
WARM,MARGIN,PATCH,SAMPLES = 4,5,5,4
EPS = 1.e-10
PIN = "db3eba9fcfc67d4e282850051b1abe3376a2cfbdba15bf5c2699f76d28f64035"
PAINT = ((139,50,24),(26,74,119))


def backward(arr,motion):
    """Sample the preceding raster at screen position plus the given displacement."""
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


def path(w,hz):
    n = hz//15
    tick = np.arange(1-WARM,10*n+1)
    p = np.clip(tick/(3*n),0.,1.)
    s = np.clip((tick-6*n)/(2*n),0.,1.)
    u = np.clip(tick/(8*n),0.,1.)
    jitter = (tick>4*n)&(tick<=6*n)
    phase = np.where(jitter,(-1.)**tick,0.)
    camera = ((p*(2.-p))[:,None]*[.75,-.25]+phase[:,None]*[.109375,.0625]
              +(s*(2.-s))[:,None]*[-.5625,.3125])
    actor = np.array([6.5,10.25])+u[:,None]*[21.,-.75]
    wind = (np.minimum(u,1.-u)*2.)[:,None]*[1.625,-.375]
    def snapped(a):
        return np.rint(a*(w/36.)*128.)/128.
    return dict(tick=tick,camera=snapped(camera),actor=snapped(actor),wind=snapped(wind),
                actor_pos=snapped(camera-actor),leaf_pos=snapped(camera-wind),
                shadow=np.rint(256.*(12.5+4.*u))/256.)


def silhouettes(a,b,r,s):
    """Independent rigid layers in world space. Front leaves can hide the runner."""
    head = ((a-.125)/1.28)**2+((b+1.125)/1.18)**2<1.
    torso = (abs(b-1.125)<1.34)&(abs(a+.12*b)<1.18-.19*b)
    legs = (b>1.9)&(b<3.375)&(abs(abs(a)-.39-.42*(b-1.9))<.33)
    arm = (a>.75)&(a<1.95)&(abs(b-.6*a+.23)<.34)
    strand = (a<-.625)&(a>-5.)&(abs(b+1.25-.12*a-.0625*a*a)<.21)
    strand |= (a<-.5)&(a>-3.875)&(abs(b+.65+.28*a)<.15625)
    body = head|torso|legs|arm
    hair = strand&~body
    # Slender stems with two tapering blades on each side.
    j = np.floor((r-6.)/7.5)
    h = s-(12.25+1.375*(j%2))
    x = r-(9.75+7.5*j)-.27*h+.019*h*h
    stem = (h>0.)&(h<12.5)&(abs(x)<.21)
    z = h%3.75
    dx = np.where(np.floor(h/3.75)%2==0,x,-x)
    blade = (h>=0.)&(h<10.)&(dx>0.)&(dx<2.6)&(abs(z-2.8+.67*dx)<.36-.075*dx)
    plant = (j>=0)&(j<3)&(stem|blade)
    figure = (hair|body)&~plant
    dye = ((torso|arm)&~head&~plant)|(plant&blade&(dx>1.))
    return figure,plant,hair&figure,dye,(hair|body)&plant


def stone(x,y):
    # Dark horizontal band behind the runner. Rock faces and fine veins elsewhere.
    face = (np.floor(x/4.)+3*np.floor((y+.17*x)/3.))%5
    vein = ((x-.32*y)%3.75<.36)|((y+.125*x)%6.25<.27)
    band = (y>=6.25)&(y<12.25)
    brightness = np.where(band,28.,np.where(vein,15.,20.+7.*face))
    return brightness,band


def illumination(x,y,offset):
    a = np.clip((y+.09*(x-18.)-offset+2.25)/4.5,0.,1.)
    return 1.-.625*(a*a*(3.-2.*a))


def render(w,h,hz):
    if (w,h) not in SIZES or hz not in RATES:
        raise ValueError((w,h,hz))
    d = path(w,hz)
    scale = w/36.
    t,y,x = np.indices((len(d["tick"]),h,w))
    a = (np.arange(SAMPLES)+.5)/SAMPLES
    dy,dx = (z.ravel() for z in np.meshgrid(a,a,indexing="ij"))
    X = (x[...,None]+dx+d["camera"][:,None,None,0:1])/scale
    Y = (y[...,None]+dy+d["camera"][:,None,None,1:2])/scale
    def at(dt):
        def layer(name):
            # Hold the exact current wall footprint fixed, moving the occluders only.
            pos = np.roll(d[name]-d["camera"],-dt,axis=0)/scale
            return X+pos[:,None,None,0:1],Y+pos[:,None,None,1:2]
        return silhouettes(*layer("actor_pos"),*layer("leaf_pos"))
    figure,plant,hair,dye,overlap = at(0)
    occ = figure|plant
    value,band = stone(X,Y)
    shadow = d["shadow"][:,None,None,None]
    lamp = illumination(X,Y,shadow)
    saved = illumination(X,Y,np.roll(shadow,1,axis=0))
    def rock(amount):
        return (value*amount)[...,None]*[.875,1.,1.25]
    rgb = rock(lamp)
    wall = rgb.mean(3)
    seen = (rgb*~occ[...,None]).mean(3)
    def fraction(z):
        return z.mean(-1)
    pc,fc,hc,pigment = map(fraction,(plant,figure,hair,dye))
    base = seen+fc[...,None]*[12.,15.,21.]+pc[...,None]*[16.,33.,22.]
    base -= fraction(dye&figure)[...,None]*[12.,15.,21.]
    base -= fraction(dye&plant)[...,None]*[16.,33.,22.]
    images = {k:(base+pigment[...,None]*col)/255.
              for k,col in zip(STREAMS[:2],PAINT,strict=True)}
    images["wall"] = wall/255.
    weights = np.stack((1.-fc-pc,fc,pc),-1)
    owner = 2-np.argmax(weights[...,::-1],-1)
    pos = np.stack([d[k] for k in ("camera","actor_pos","leaf_pos")],1)
    delta = np.diff(pos,axis=0,prepend=pos[:1])
    guides = {}
    for key in STREAMS:
        exact = delta[t,owner if key!="wall" else 0]
        prev = np.concatenate((exact[:1],exact[:-1]))
        omit = (x//4+2*(y//3)+t)%7==0
        broken = np.where(omit[...,None],0.,np.rint(prev*4.)/4.)
        guides[key] = dict(exact=exact,broken=broken)
    tick = d["tick"][:,None,None]
    panel = np.array([1.,.5,1.,.25,0.,1.,.75,1.])[(x//3+3*(y//4)+t)%8]
    trust = np.where((tick>0)&(tick<=8*(hz//15)+1),panel,1.)
    past_actor,past_leaf = at(-1)[:2]
    d.update(trust=trust,owner=owner,figure=fc,plant=pc,hair=hc,pigment=pigment,
             overlap=fraction(overlap),band=band.all(-1),unchanged_light=rock(saved).mean(3)/255.,
             prior_actor=fraction(past_actor),prior_leaf=fraction(past_leaf))
    for j in (1,2):
        f,g = at(j)[:2]
        d["future"+str(j)] = ~(f|g).any(-1)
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


def adjacent(z):
    return np.logical_or.reduce([np.roll(z,j,k) for j in (1,-1) for k in (1,2)])


def layers(w,h,hz):
    images,guides,d = render(w,h,hz)
    t,y,x = np.indices(d["owner"].shape)
    core = (t>=WARM)&(x>=MARGIN)&(x<w-MARGIN)&(y>=MARGIN)&(y<h-MARGIN)
    n = hz//15
    tick = d["tick"][:,None,None]
    fg = d["figure"]+d["plant"]
    clear = core&(fg==0.)
    covered = core&(fg>0.)
    prior = (d["prior_actor"]+d["prior_leaf"])>0.
    reveal = clear&prior
    actor = reveal&(d["prior_actor"]>0.)&(d["prior_leaf"]==0.)
    blank = images["wall"]
    def changed(a,b):
        return (abs(a-b).max(-1)*255.)>EPS
    prev = np.roll(blank,1,axis=0)
    old = d["unchanged_light"]
    shift = changed(old,prev)
    shade = changed(blank,old)
    open_both = clear&(np.roll(fg,1,axis=0)==0.)
    same = open_both&~changed(blank,prev)
    near = adjacent(fg>0.)
    painted = adjacent(d["pigment"]>0.)
    # Outside the three-step axial neighbourhood, the two colour inputs
    # coincide throughout the current local footprint.
    paint3 = d["pigment"]>0.
    for _ in range(3):
        paint3 |= adjacent(paint3)
    remote = clear&~paint3
    flat = clear&d["band"]&~changed(blank,np.array([.875,1.,1.25])*28./255.)
    recent = np.logical_or.reduce([np.roll(d["figure"]>0.,i,axis=0) for i in (1,2,3)])
    stable = core&(tick>8*n+1)
    c = d["trust"]
    z = dict(all=core,valid=core,clear=clear,covered=covered,figure=core&(d["figure"]>0),
             plant=core&(d["plant"]>0),hair=core&(d["hair"]>0),overlap=core&(d["overlap"]>0.),
             thin=covered&(fg<=.25),border=covered&(fg<1.),track=core&(d["pigment"]>0.),
             reveal=reveal,hide=covered&~prior,actor_reveal=actor,flat_reveal=actor&flat,
             plant_reveal=reveal&(d["prior_leaf"]>0.),flat=flat,near=clear&near,
             hue_near=clear&painted,hue_far=clear&~painted,still_near=same&painted,
             hue_remote=remote,hue_departed=remote&np.roll(paint3,1,axis=0),
             flat_trail=flat&~near&recent,coverage_change=core&(fg!=np.roll(fg,1,axis=0)),
             still_far=same&~near,constant=same,camera_only=open_both&shift&~shade,
             shadow_only=open_both&shade&~shift,both_change=open_both&shift&shade,
             motion=core&(tick<=8*n),brake=core&(tick<=3*n),
             pause=core&(tick>3*n)&(tick<=4*n),jitter=core&(tick>4*n)&(tick<=6*n),
             restart=core&(tick>6*n)&(tick<=8*n),halt=core&(tick==8*n+1),
             final=stable,final_wall=stable&clear,last=core&(t==len(t)-1),
             missing=core&(c==0.),partial=core&(c>0.)&(c<1.),full=core&(c==1.))
    tt,b,a = np.where(reveal)
    world = np.column_stack((a,b))+d["camera"][tt]
    ok = np.ones(len(tt),bool)
    for j in (1,2):
        k = tt+j
        u,v = np.floor(world-d["camera"][k]+.5).astype(int).T
        ok &= d["future"+str(j)][tt,b,a]&clear[k,v,u]
    for j in (0,1,2):
        k = tt[ok]+j
        u,v = np.floor(world[ok]-d["camera"][k]+.5).astype(int).T
        mask = np.zeros_like(core)
        mask[k,v,u] = True
        z["open"+str(j)] = mask
    groups = {}
    for key,mv in guides["event"].items():
        previous = backward(fg,mv)
        touched = clear&(previous>0.)
        groups[key] = dict(other=touched,same=clear&~touched,full_other=touched&(c==1.),
                           partial_other=touched&(c>0.)&(c<1.),flat_other=touched&flat,
                           hue_other=clear&(backward(d["pigment"],mv)>0.))
    return freeze((images,guides,z,groups,d))


def check():
    h = hashlib.sha256()
    total = dict(cases=0,frames=0,pixels=0,counts={},by_guide={g:{} for g in GUIDES})
    for w,height in SIZES:
        for hz in RATES:
            data = layers(w,height,hz)
            _,_,z,b,_ = data
            n = len(z["all"])
            repeat = len(PHASES)*len(NETWORKS)
            cases = repeat*len(GUIDES)
            total["cases"] += cases
            total["frames"] += n*cases
            total["pixels"] += w*height*n*cases
            h.update(np.array([w,height,hz],dtype="<i4").tobytes())
            for key,v in arrays(data):
                h.update(key.encode()+b"\0"+np.array(v.shape,dtype="<i4").tobytes())
                h.update(v.astype({"b":"u1","i":"<i8","f":"<f8"}[v.dtype.kind],copy=False).tobytes())
            for target,source,mult in [(total["counts"],z,cases)]+[
                    (total["by_guide"][k],b[k],repeat) for k in GUIDES]:
                for k,v in source.items():
                    target[k] = target.get(k,0)+int(v.sum())*mult
    return dict(sha256=h.hexdigest(),**total)


if __name__=="__main__":
    data = check()
    print(json.dumps(data,indent=2))
    if data["sha256"]!=PIN:
        raise RuntimeError("Canopy girdi özeti değişti")
