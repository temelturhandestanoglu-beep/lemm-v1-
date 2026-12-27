"""Loopshade. Two returns to identical images after reversing a bent camera path."""
import hashlib
import json
import numpy as np

SIZES = ((28,20),(35,25))
RATES = (26,39)
NETWORKS = ("wide","fine")
PHASES = (0,1)
GUIDES = ("exact","broken")
STREAMS = ("event","wall","steady")
LEVELS = (0.,.125,.625,.875,1.)
WARM,MARGIN,PATCH,SAMPLES = 4,5,5,8
EPS = 1.e-10
PIN = "f6b454aa60452f46c359daafaa8195e9cbf5f122d5bd6d99622cc2fa58b5d12f"


def backward(arr,motion):
    """Sample a previous raster using backwards pixel displacement."""
    t,y,x = np.indices(motion.shape[:3])
    t = np.maximum(t-1,0)
    u = (x+motion[...,0]).clip(0,arr.shape[2]-1)
    v = (y+motion[...,1]).clip(0,arr.shape[1]-1)
    a,b = u.astype(int),v.astype(int)
    tail = (1,)*(arr.ndim-3)
    f,g = (u-a).reshape(*u.shape,*tail),(v-b).reshape(*v.shape,*tail)
    def line(j):
        return (1.-f)*arr[t,j,a]+f*arr[t,j,np.minimum(a+1,arr.shape[2]-1)]
    return (1.-g)*line(b)+g*line(np.minimum(b+1,arr.shape[1]-1))


def path(w,hz):
    n = hz//13
    tick = np.arange(1-WARM,7*n+5)
    u = np.clip(tick/(2*n),0.,1.)
    # Slow down to rest, pass the origin, then reverse without a pause.
    a = 1.-(1.-u)**2
    a = np.where(tick>3*n,1.-(tick-3*n)/(2*n),a)
    a = np.where(tick>6*n,np.minimum((tick-7*n)/(2*n),0.),a)
    cam = np.stack((3.125*a,(-1.875+.875*a)*a),axis=-1)
    figure = [14.,9.75]+a[:,None]*[-4.625,.75]-1.25*cam
    pos = np.rint(np.stack((-cam,figure),axis=1)*(w/28.)*128.)/128.
    delta = -np.diff(pos,axis=0,prepend=pos[:1])
    # Two moving bands switch from shadow to glare at the first stop and second turn.
    sign = np.select([(tick>0)&(tick<=2*n),(tick>2*n)&(tick<=3*n),
                      (tick>3*n)&(tick<5*n),(tick>5*n)&(tick<=6*n),
                      (tick>6*n)&(tick<7*n)],[-1,1,-1,-1,1],0)
    return tick,pos,delta,sign


def figure(a,b):
    # Loose curved hair, a hood and a flared mantle cut by four narrow slits.
    head = ((a+.5)/2.25)**2+((b+1.25)/2.625)**2 < 1.
    hood = (b>-.75)&(b<5.375)&(abs(a-.5)<2.125+.4375*b)
    u = a-.3125*b+.0625*b*b
    slit = hood&(b>.75)&(b<4.875)&(abs(u-1.)<2.5)&(abs((u-.375+.625)%1.25-.625)<.203125)
    v = a+.375*(b+2.)+.078125*(b+2.)**2
    hair = (v>1.5)&(v<7.)&(b> -5.25+.375*v)&(b<2.875-.125*v)&(abs((v-2.+.5)%1.-.5)<.1328125)
    cloth = head|(hood&~slit)
    edge = hood&~slit&(b>4.875)
    return cloth|hair,hair&~cloth,slit&~hair&~head,edge


def render(w,h,hz):
    if (w,h) not in SIZES or hz not in RATES:
        raise ValueError((w,h,hz))
    tick,pos,delta,sign = path(w,hz)
    n = hz//13
    t,y,x = np.indices((len(tick),h,w))
    scale = 28./w
    count = {k:np.zeros_like(t) for k in
             ("body","hair","slit","flat","prior","prior_hair","passage","lit")}
    rgb = {k:np.zeros((*t.shape,3)) for k in STREAMS}
    steps = (np.arange(SAMPLES)+.5)/SAMPLES
    X = x[...,None]+steps
    def xy(origin):
        # Keep integer multiplication before division. At width 35 multiplying by
        # rounded 0.8 would move exact subpixel edge ties onto the other side.
        return ((X-origin[:,None,None,0:1])*28./w,(Y-origin[:,None,None,1:2])*28./w)
    # All coordinates below are screen translations. The prior footprint follows
    # the current wall. The passage test follows the initial wall through time.
    prior = np.concatenate((pos[:1,1],pos[:-1,1]))-delta[:,0]
    passage = pos[:,1]-pos[:,0]
    light = sign[:,None,None,None]
    moving = (12.25+1.75*pos[:,0,0]*scale)[:,None,None,None]
    for dy in steps:
        Y = y[...,None]+dy
        a,b = xy(pos[:,0])
        flat = (b>=7.)&(b<12.875)&(a>5.)&(a<23.)
        ring = (a-15.)**2+1.25*(b-7.5)**2
        pigment = np.where(flat,0.,np.where((ring%27.)<6.,-4.,np.where((a+.25*b)%4.<1.,5.,1.)))
        rock = [24.,30.,39.]+pigment[...,None]
        ribbon = np.clip(1.375-abs(a+.5*(b-10.)-moving)/6.,0.,1.)
        glow = ribbon[...,None]*np.where((light>0)[...,None],[47.,91.,62.],[-14.,-18.,-21.])
        wall = rock+np.where((light!=0)[...,None],glow,0.)
        body,hair,slit,edge = figure(*xy(pos[:,1]))
        cloth = np.where(edge[...,None],[69.,35.,51.],
                         np.where(hair[...,None],[4.,6.,13.],[10.,14.,20.]))
        rgb["event"] += np.where(body[...,None],cloth,wall).sum(3)
        rgb["wall"] += wall.sum(3)
        rgb["steady"] += np.where(body[...,None],cloth,rock).sum(3)
        hidden,fringe,_,_ = figure(*xy(prior))
        seen = figure(*xy(passage))[0]
        for key,z in (("body",body),("hair",hair),("slit",slit),("flat",flat),
                      ("prior",hidden),("prior_hair",fringe),("passage",seen),
                      ("lit",~body&(ribbon>0.)&(light!=0))):
            count[key] += z.sum(-1)
    images = {k:a/(SAMPLES**2*255.) for k,a in rgb.items()}
    d = {k:v/SAMPLES**2 for k,v in count.items()}
    owner = (d["body"]>=.5).astype(int)
    mass = np.stack((1.-d["body"],d["body"]),-1)
    u = tick[:,None,None]
    active = (u>0)&(u<=7*n)
    cell = (x//2+3*(y//3)+5*t)%9
    delay = (u==2*n+1)|(u==3*n+1)|(u==6*n+1)
    guides = {}
    for k in STREAMS:
        exact = delta[t,np.zeros_like(owner) if k=="wall" else owner]
        lag = np.concatenate((exact[:1],exact[:-1]))
        wrong = np.where((cell<2)[...,None],exact,-exact)
        wrong = np.where((cell==3)[...,None],0.,wrong)
        wrong = np.where((cell==4)[...,None],lag[t,np.minimum(y+2,h-1),x],wrong)
        wrong = np.where((cell>=5)[...,None],
                         np.where((x<w//2)[...,None],[3.5,-.875],[-3.5,.875]),wrong)
        bad = np.where(delay[...,None],lag,wrong)
        guides[k] = dict(exact=exact,broken=np.where(active[...,None],bad,0.))
    trust = np.array([1.,.125,1.,.625,1.,0.,.875,1.,1.])[(x//3+2*(y//2)+4*t)%9]
    trust = np.where(active&(u!=5*n)&(u!=7*n),trust,1.)
    # Compare a revisit with the last warm image in the same display phase.
    anchor = WARM-1-(tick%2)
    d.update(tick=tick,pos=pos,delta=delta,sign=sign,owner=owner,mass=mass,trust=trust,anchor=anchor)
    return images,guides,d


def arrays(data,path=""):
    if isinstance(data,np.ndarray):
        yield path,data
    else:
        items = sorted(data.items()) if isinstance(data,dict) else enumerate(data)
        for k,v in items:
            yield from arrays(v,path+"/"+str(k))


def freeze(data):
    for _,a in arrays(data):
        a.flags.writeable = False
    return data


def inputs(w,h,hz):
    images,guides,d = render(w,h,hz)
    return freeze((images,guides,d["trust"]))


def layers(w,h,hz):
    images,guides,d = render(w,h,hz)
    n = hz//13
    t,y,x = np.indices(d["owner"].shape)
    u = d["tick"][:,None,None]
    core = (t>=WARM)&(y>=MARGIN)&(y<h-MARGIN)&(x>=MARGIN)&(x<w-MARGIN)
    clear = core&(d["body"]==0.)
    flat = clear&(d["flat"]==1.)
    reveal = clear&(d["prior"]>0.)
    hair = core&(d["hair"]>0.)
    wrong = (guides["event"]["exact"]!=guides["event"]["broken"]).any(-1)
    c = d["trust"]
    full = core&(c==1.)
    final = core&(u>7*n)
    glow = d["sign"][:,None,None]
    z = dict(all=core,valid=core,clear=clear,flat=flat,body=core&(d["body"]>0.),hair=hair,
             thin=hair&(d["hair"]<=.25),slit=core&(d["slit"]>0.),reveal=reveal,
             hair_reveal=clear&(d["prior_hair"]>0.),flat_reveal=reveal&flat,
             shadow=clear&(glow<0)&(d["lit"]>0.),glare=clear&(glow>0)&(d["lit"]>0.),
             switch=clear&(d["lit"]>0.)&((u==2*n+1)|(u==6*n+1)),
             motion=core&np.any(d["delta"][:,0]!=0.,axis=-1)[:,None,None],
             brake=core&(u>n)&(u<=2*n),halt=core&(u==2*n+1),pause=core&(u>2*n)&(u<=3*n),
             reverse1=core&(u==3*n+1),reverse2=core&(u==6*n+1),
             final=final,final_wall=final&clear,last=core&(t==len(t)-1),
             missing=core&(c==0.),partial=core&(c>0.)&(c<1.),full=full,
             full_wrong=full&wrong,full_wrong_wall=full&wrong&clear)
    first = d["passage"][(d["tick"]>0)&(d["tick"]<5*n)].max(0)>0.
    second = d["passage"][(d["tick"]>5*n)&(d["tick"]<7*n)].max(0)>0.
    for key,tick,hidden in (("home1",5*n,first),("home2",7*n,second)):
        home = z[key] = core&(u==tick)
        z[key+"_wall"] = home&clear
        z[key+"_covered"] = home&clear&hidden
        z[key+"_exposed"] = home&clear&~hidden
        z[key+"_flat"] = home&flat
        z[key+"_flat_covered"] = home&flat&hidden
        z[key+"_flat_exposed"] = home&flat&~hidden
    # Open wall samples are matched across three frames with a stationary camera.
    still = (d["delta"][:,0]==0.).all(-1)[:,None,None]
    opened = reveal&(t+2<len(t))
    for j in (1,2):
        opened &= np.roll(clear&still,-j,axis=0)
    for j in range(3):
        z["open"+str(j)] = np.roll(opened,j,axis=0)
    by = {}
    support = {}
    for name,mv in guides["event"].items():
        past = backward(d["mass"],mv)
        own = support[name] = past[t,y,x,d["owner"]]
        by[name] = dict(other=core&(own<1.),weak=core&(own<.25),full_weak=full&(own<.25),
                        body_on_wall=clear&(past[...,1]>0.))
    z["full_lost"] = full&(support["broken"]==0.)&(support["exact"]>=.5)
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
    if data["sha256"]!=PIN:
        raise RuntimeError("Loopshade girdi özeti uyuşmuyor")
    print(json.dumps(data,indent=2))
