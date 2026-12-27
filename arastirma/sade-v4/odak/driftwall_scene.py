"""Frozen two-layer stress input. Generate geometry only, no display model."""
import hashlib
import json
import numpy as np

SIZES = ((32,24),(44,33))
RATES = (32,56)
GUIDES = ("exact","late")
PHASES = (0,1)
NETWORKS = ("wide","fine")
STREAMS = ("event","wall")
LEVELS = (0.,.125,.375,.625,.875,1.)
WARM,MARGIN,PATCH = 4,5,5
EPS = 1.e-10
PIN = "f0ef11d221608f3a3ce5c2522361ae9ddd3bcd17e26dccd9756bf3f8dd827b80"


def step(v):
    return np.diff(v,axis=0,prepend=v[:1])


def footprint(material,vectors):
    """Fraction of bilinear support taken from a different surface ID."""
    t,y,x = np.indices(material.shape)
    h,w = material.shape[1:]
    u = (x+vectors[...,0]).clip(0,w-1)
    v = (y+vectors[...,1]).clip(0,h-1)
    a,b = u.astype(int),v.astype(int)
    wrong = np.zeros_like(u,dtype=float)
    for i,wx in enumerate((1.-(u-a),u-a)):
        for j,wy in enumerate((1.-(v-b),v-b)):
            before = material[(t-1).clip(0),np.minimum(b+j,h-1),np.minimum(a+i,w-1)]
            wrong += wx*wy*(before != material)
    return wrong.clip(0.,1.)


def sources(w,h,hz):
    scale = w/32.
    t,y,x = np.indices((WARM+5*hz//8,h,w))
    stop = 3*hz//8
    tick = (t[:,0,0]-WARM+1).clip(0,stop)
    n = tick[:,None,None]
    # The last moving step is nonzero on both axes at both sampling rates.
    distance = scale*np.array([6.,3.])
    cam = np.ceil(distance).astype(int)-np.ceil((1.-tick[:,None]/stop)*distance).astype(int)
    X = x+cam[:,None,None,0]
    Y = y+cam[:,None,None,1]
    u,v = (X+.5)/scale-18.75,(Y+.5)/scale-13.25
    angle = .173+2.14*tick/stop
    c,s = np.cos(angle)[:,None,None],np.sin(angle)[:,None,None]
    # Work in the rotating frame of the wheel. No opacity, blur or antialiasing.
    a,b = c*u+s*v,c*v-s*u
    radius = np.hypot(u,v)
    ring = (7.12 <= radius) & (radius < 7.92)
    hub = radius < 1.74
    wires = np.zeros_like(hub)
    metal = np.empty((*a.shape,3))
    metal[...] = [41.,36.,59.]
    for j in range(9):
        theta = j*(2.*np.pi/9.)
        along = np.cos(theta)*a+np.sin(theta)*b
        across = np.cos(theta)*b-np.sin(theta)*a
        spoke = (along > .8) & (radius < 7.12) & ~hub & (abs(across-.04*along) < (.21,.34,.47)[j%3])
        metal[spoke] = ([121.,143.,159.],[22.,26.,28.],[164.,69.,25.])[j%3]
        wires |= spoke
    metal[ring & (a+b > .5)] = [176.,153.,93.]
    metal[hub & (a > -.4)] = [69.,84.,121.]
    solid = ring | hub | wires
    # The backing is attached to the world. Its shadow is not a moving object ID.
    mortar = (Y%6 == 1) | ((X+4*(Y//6))%13 == 2)
    fleck = ((5*X+7*Y+3*X*Y)%11)-5.
    weave = 9.*np.sin(.58*(X-2.*Y))+5.*np.cos(1.61*Y)
    stone = np.stack((48.+weave,54.-.44*weave,71.+.62*weave),-1)+fleck[...,None]
    stone[mortar] = [18.,15.,23.]
    copper = (X-3*Y)%17 == 3
    stone[copper] = [157.,72.,26.]
    stripe = (X+2*Y)%19 == 8
    stone[stripe] = [24.,119.,144.]
    slat = ((2.*X-Y)/scale+41.*n/stop)%15.
    shadow = slat < 5.25
    # A cold source and a warm source exchange every 1/16 second.
    warm = ((16*n//hz)%2) == 1
    light = np.where(warm[...,None],[1.37,1.07,.86],[.79,1.06,1.52])
    wall = np.where(shadow[...,None],stone*[.31,.28,.34],stone*light)
    images = {"event":np.where(solid[...,None],metal,wall)/255.,"wall":wall/255.}
    # Current to previous motion. Rotate only on the foreground surface.
    wall_mv = np.broadcast_to(step(cam)[:,None,None,:],(*x.shape,2)).astype(float)
    da = -step(angle)[:,None,None]
    du = (np.cos(da)-1.)*u-np.sin(da)*v
    dv = np.sin(da)*u+(np.cos(da)-1.)*v
    event_mv = wall_mv+np.where(solid[...,None],scale*np.stack((du,dv),-1),0.)
    # Controlled loss with identical exposure for event, empty and both guides.
    # Neither the correct vector nor any colour difference influences this grid.
    active = (t >= WARM) & (t <= WARM+stop)
    phase = (x//3+3*(y//2)+5*(t-WARM))%len(LEVELS)
    trust = np.where(active,np.asarray(LEVELS)[phase],1.)
    guides = {}
    for k,exact in zip(STREAMS,(event_mv,wall_mv),strict=True):
        late = np.concatenate((exact[:1],exact[:-1]))
        guides[k] = dict(exact=exact,late=late)
    d = dict(wheel=solid,wires=wires,ring=ring,hub=hub,track=copper|stripe,
             shadow=shadow,angle=angle,camera=cam,trust=trust)
    return images,guides,d


def layers(w,h,hz):
    if (w,h) not in SIZES or hz not in RATES:
        raise ValueError((w,h,hz))
    images,guides,d = sources(w,h,hz)
    wheel = d["wheel"]
    t,y,x = np.indices(wheel.shape)
    core = (t>=WARM) & (x>=MARGIN) & (x<w-MARGIN) & (y>=MARGIN) & (y<h-MARGIN)
    clear = core & ~wheel
    stop = WARM+3*hz//8
    # An exact screen address exists for each previous point on the wall.
    dx,dy = (guides["wall"]["exact"][...,j].astype(int) for j in (0,1))
    at = (np.maximum(t-1,0),(y+dy).clip(0,h-1),(x+dx).clip(0,w-1))
    reveal = clear & wheel[at]
    shadow = d["shadow"]
    change = clear & (shadow != shadow[at])
    border = np.zeros_like(wheel)
    for j in (1,2):
        border |= (wheel != np.roll(wheel,1,j)) | (wheel != np.roll(wheel,-1,j))
    final = core & (t>stop)
    common = dict(all=core,clear=clear,covered=core&wheel,wire=core&d["wires"],
                  ring=core&d["ring"],border=core&border,track=clear&d["track"],
                  reveal=reveal,shadow=change&shadow,sun=change&~shadow,
                  shadow_reveal=change&reveal,halt=core&(t==stop),final=final,
                  final_wall=final&clear,last=core&(t==len(t)-1))
    # Open for three consecutive frames. The point remains fixed in world space.
    tt,yy,xx = np.where(reveal)
    world = np.column_stack((xx,yy))+d["camera"][tt]
    ok = np.ones(len(tt),bool)
    for j in (1,2):
        u,v = (world-d["camera"][tt+j]).T
        ok &= clear[tt+j,v,u]
    for j in range(3):
        k = tt[ok]+j
        u,v = (world[ok]-d["camera"][k]).T
        q = np.zeros_like(core)
        q[k,v,u] = True
        common["open"+str(j)] = q
    c = d["trust"]
    partial = core & (c>0.) & (c<1.)
    common.update(missing=core&(c==0.),full=core&(c==1.),partial=partial,
                  mixed_reveal=partial&reveal,halt_partial=partial&(t==stop))
    for i,v in enumerate(LEVELS[1:-1]):
        common["partial"+str(i)] = core & (c==v)
    masses = {name:footprint(wheel,guides["event"][name]) for name in GUIDES}
    # Matched comparison of exactly the same pixels under the two vector choices.
    common["late_only"] = partial & (masses["exact"]<=EPS) & (masses["late"]>EPS)
    common["both_bad"] = partial & (masses["exact"]>EPS) & (masses["late"]>EPS)
    d["wrong_mass"] = masses
    groups = {}
    for name,m in masses.items():
        wrong = partial & (m>EPS)
        groups[name] = dict(same=partial&~wrong,wrong=wrong,
                            wrong_all=partial&(m>=1.-EPS),wrong_some=wrong&(m<1.-EPS),
                            wrong_wall=wrong&clear,wrong_wheel=wrong&wheel,
                            wrong_wire=wrong&d["wires"],wrong_shadow=wrong&change,
                            full_wrong=common["full"]&(m>EPS))
    result = images,guides,common,groups,d
    for _,arr in arrays(result):
        arr.flags.writeable = False
    return result


def arrays(obj,path=""):
    if isinstance(obj,np.ndarray):
        yield path,obj
    else:
        items = sorted(obj.items()) if isinstance(obj,dict) else enumerate(obj)
        for k,v in items:
            yield from arrays(v,path+"/"+str(k))


def check():
    digest = hashlib.sha256()
    counts = {}
    by_guide = {v:{} for v in GUIDES}
    frames = pixels = cases = 0
    for w,h in SIZES:
        for hz in RATES:
            bundle = layers(w,h,hz)
            _,_,common,groups,_ = bundle
            n = len(common["all"])
            mult = len(NETWORKS)*len(PHASES)
            frames += n*mult*len(GUIDES)
            pixels += w*h*n*mult*len(GUIDES)
            cases += mult*len(GUIDES)
            digest.update(np.array([w,h,hz],dtype="<i4").tobytes())
            for key,v in arrays(bundle):
                digest.update(key.encode()+b"\0"+np.array(v.shape,dtype="<i4").tobytes())
                digest.update(v.astype({"b":"u1","i":"<i8","f":"<f8"}[v.dtype.kind],copy=False).tobytes())
            for k,mask in common.items():
                counts[k] = counts.get(k,0)+mult*len(GUIDES)*int(mask.sum())
            for name,zones in groups.items():
                row = by_guide[name]
                for k,mask in zones.items():
                    row[k] = row.get(k,0)+mult*int(mask.sum())
    return dict(sha256=digest.hexdigest(),cases=cases,frames=frames,pixels=pixels,
                counts=counts,by_guide=by_guide)


if __name__ == "__main__":
    out = check()
    print(json.dumps(out,indent=2))
    if out["sha256"] != PIN:
        raise RuntimeError("Driftwall girdileri değişti")
