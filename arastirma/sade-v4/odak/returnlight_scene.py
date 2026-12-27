"""Returnlight. Odd and even phase returns after two locally identical releases."""
import hashlib
import json
import numpy as np

SIZES = ((26,24),(32,30))
RATES = (22,33)
NETWORKS = ("wide","fine")
PHASES = (0,1)
GUIDES = ("exact","broken")
STREAMS = ("event","lamp","wall")
LEVELS = (0.,.25,.5,.75,1.)
WARM,MARGIN,PATCH,SAMPLES = 4,5,5,8
SHORT,LONG = 3,8
EPS = 1.e-10
PIN = "c5b2494c8aaedb06e54f40ded4c3794c26f7ce9cca90da4be1be14ea5661a8ea"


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


def timeline(w,h,hz):
    n = hz//11
    refs = np.array([WARM-1,WARM-1+2*n+1+SHORT])
    cuts = refs+[2*n+1,2*n+2]
    t = np.arange(cuts[-1]+LONG+1)
    phase_ref = WARM-1-((t-WARM+1)%2)
    # The second excursion repeats the middle pose for one additional frame.
    j = np.zeros_like(t)
    for i,(ref,cut) in enumerate(zip(refs,cuts,strict=True)):
        u = t-ref
        j = np.where((u>0)&(t<cut),u-i*(u>n),j)
    travel = np.minimum(j,2*n-j)/n
    camera = np.stack((1.375*travel,-.875*travel),axis=-1)
    wall = -camera
    # A bright slider travels behind the opaque rim. When fully retracted it
    # lies outside the aperture and contributes neither pixels nor vectors.
    lateral = np.where(j>0,-8.25*(1.-j/(2*n)),8.25)
    plate = wall.copy()
    plate[:,0] += lateral
    # Before a new pass the invisible slider is reset to the opposite side.
    plate[refs,0] = -8.25
    pos = np.rint(np.stack((wall,plate),1)*[w/26.,h/24.]*128.)/128.
    delta = -np.diff(pos,axis=0,prepend=pos[:1])
    return dict(refs=refs,cuts=cuts,phase_ref=phase_ref,stage=j,pos=pos,delta=delta)


def stone(a,b):
    # Hairline concentric engravings in the upper part, uninterrupted slate below.
    r = (a+.625)**2+1.5*(b+3.)**2
    arc = (b<-.375)&(((r>1.5)&(r<2.625))|((r>7.5)&(r<9.5))|((r>19.)&(r<21.75)))
    tick = (b<-.375)&(abs(a+.4375*b+.875)<.140625)
    mark = arc|tick
    groove = (abs(a)>5.)&((a+.1875*b)%3.25<.375)
    flat = (b>=.5)&(abs(a)<5.)
    rock = np.where(groove[...,None],[10.,16.,23.],[19.,25.,34.])
    rgb = np.where(arc[...,None],[61.,42.,26.],np.where(tick[...,None],[35.,69.,73.],rock))
    return rgb,mark,flat


def render(w,h,hz):
    if (w,h) not in SIZES or hz not in RATES:
        raise ValueError((w,h,hz))
    data = timeline(w,h,hz)
    stage,pos,delta = (data[k] for k in ("stage","pos","delta"))
    n = hz//11
    t,y,x = np.indices((len(stage),h,w))
    raw = {k:np.zeros((*t.shape,3)) for k in STREAMS}
    cover = {k:np.zeros_like(t) for k in ("plate","lip","mark","flat","aperture","hidden")}
    q = (np.arange(SAMPLES)+.5)/SAMPLES
    gain = (stage/(2*n))[:,None,None,None,None]
    X = x[...,None]+q
    a = (X-pos[:,0,0,None,None,None])*26./w-13.
    u = (X-pos[:,1,0,None,None,None])*26./w-13.
    for offset in q:
        b = (y[...,None]+offset-pos[:,0,1,None,None,None])*24./h-12.
        rock,mark,flat = stone(a,b)
        aperture = (abs(a)<3.875)&(abs(b)<7.5)&(abs(a)+.5*abs(b)<7.)
        plate = aperture&(abs(u)<4.)
        lip = plate&((abs(u)>3.5)|(abs(b)>6.625))
        white = np.array([137.,104.,75.])
        slider = np.where(lip[...,None],[57.,81.,94.],white)
        # Projected light does not occlude or change the wall's motion field.
        light = rock+gain*(white-rock)
        raw["wall"] += rock.sum(3)
        raw["lamp"] += np.where(aperture[...,None],light,rock).sum(3)
        raw["event"] += np.where(plate[...,None],slider,rock).sum(3)
        for k,f in (("plate",plate),("lip",lip),("mark",mark),("flat",flat),
                    ("aperture",aperture),("hidden",plate&mark)):
            cover[k] += f.sum(-1)
    images = {k:v/(SAMPLES**2*255.) for k,v in raw.items()}
    data.update({k:v/SAMPLES**2 for k,v in cover.items()})
    owner = (data["plate"]>=.5).astype(int)
    mass = np.stack((1.-data["plate"],data["plate"]),axis=-1)
    moving = stage[t]>0
    release = np.isin(t,data["cuts"])
    # Confidence is common across streams. Both arrivals and all still frames
    # have full confidence, including deliberately incorrect motion on arrival.
    tile = (2*(x//3)+y//2+t)%8
    confidence = np.array([1.,.25,.75,1.,0.,1.,.5,1.])[tile]
    trust = np.where(moving,confidence,1.)
    guides = {}
    for name in STREAMS:
        exact = delta[t,owner if name=="event" else np.zeros_like(owner)]
        lag = np.concatenate((exact[:1],exact[:-1]))
        cell = (x//2+2*(y//2)+3*t)%7
        bad = np.where((cell<=1)[...,None],exact,-exact)
        bad = np.where((cell==3)[...,None],0.,bad)
        bad = np.where((cell==4)[...,None],lag,bad)
        bad = np.where((cell>=5)[...,None],[2.875,-1.375],bad)
        # Different previous surfaces in lagged blocks. Shared false motion
        # elsewhere permits matched comparisons with the same current guide.
        delayed = np.where((((x+y)%3)==0)[...,None],[-2.25,.625],lag)
        guides[name] = dict(exact=exact,broken=np.where(release[...,None],delayed,
                                  np.where(moving[...,None],bad,0.)))
    data.update(owner=owner,mass=mass,trust=trust)
    return images,guides,data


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


def local(mask,width):
    k = width//2
    windows = np.lib.stride_tricks.sliding_window_view(mask,(width,width),axis=(1,2))
    out = np.zeros_like(mask)
    out[:,k:-k,k:-k] = windows.all(axis=(-1,-2))
    return out


def layers(w,h,hz):
    images,guides,d = render(w,h,hz)
    t,y,x = np.indices(d["owner"].shape)
    core = (t>=WARM)&(x>=MARGIN)&(x<w-MARGIN)&(y>=MARGIN)&(y<h-MARGIN)
    first,last = d["cuts"]
    release = core&((t==first)|(t==last))
    active = core&(d["stage"][t]>0)
    short = core&(t>first)&(t<=first+SHORT)
    long = core&(t>last)
    flat,etched = d["flat"]==1.,d["mark"]>0.
    bare = d["plate"]==0.
    free = core&bare
    clear = core&(d["aperture"]==0.)
    full = core&(d["trust"]==1.)
    wrong = (guides["event"]["exact"]!=guides["event"]["broken"]).any(-1)
    # The two current images and prior images agree exactly across the
    # entire neighbourhood, despite distinct prior geometry and motion.
    same = (images["event"]==images["lamp"]).all(-1)
    pair = same&np.roll(same,1,axis=0)
    prior_plate = np.roll(d["plate"]==1.,1,axis=0)
    different_motion = (guides["event"]["exact"]!=guides["lamp"]["exact"]).any(-1)
    visible = release&prior_plate&np.roll(different_motion,1,axis=0)
    matched = visible&local(pair,5)
    reveal = release&np.roll(d["plate"]>0.,1,axis=0)
    z = dict(all=core,valid=core,active=active,clear=clear,wall=free,flat=free&flat,
             mark=free&etched,thin=free&etched&(d["mark"]<=.25),
             plate=core&~bare,lip=core&(d["lip"]>0.),hidden=core&(d["hidden"]>0.),
             release=release,reveal=reveal,matched3=visible&local(pair,3),matched5=matched,
             matched_flat=matched&flat,matched_mark=matched&etched,
             odd=core&(t==first),even=core&(t==last),short=short,long=long,final=long,
             last=core&(t==last+LONG),missing=core&(d["trust"]==0.),
             partial=core&(d["trust"]>0.)&(d["trust"]<1.),full=full,
             full_wrong=full&wrong,full_wrong_wall=full&wrong&bare)
    for key,cut in (("odd",first),("even",last)):
        for suffix,mask in (("matched",matched),("flat",matched&flat),("mark",matched&etched)):
            z[key+"_"+suffix] = mask&(t==cut)
        for j in range(4):
            z[key+"_open"+str(j)] = np.roll(matched&(t==cut),j,axis=0)
    for label,cut,length in (("short",first,SHORT),("long",last,LONG)):
        for j in range(1,length+1):
            z[label+str(j)] = core&(t==cut+j)
        for suffix,m in (("flat",flat),("mark",etched),("matched",np.broadcast_to(matched[first],t.shape))):
            z[label+"_"+suffix] = z[label]&m
    by = {}
    support = {}
    for name,mv in guides["event"].items():
        prior = backward(d["mass"],mv)
        own = support[name] = prior[t,y,x,d["owner"]]
        common = (mv==guides["lamp"][name]).all(-1)
        by[name] = dict(other=core&(own<1.),weak=core&(own<.25),full_weak=full&(own<.25),
                        plate_on_wall=free&(prior[...,1]>0.),matched_guide=matched&common)
    z["full_lost"] = full&(support["exact"]>=.5)&(support["broken"]==0.)
    return freeze((images,guides,z,by,d))


def check(generated=None):
    digest = hashlib.sha256()
    total = dict(cases=0,frames=0,pixels=0,counts={},by_guide={g:{} for g in GUIDES})
    for w,h in SIZES:
        for hz in RATES:
            data = layers(w,h,hz) if generated is None else generated[w,h,hz]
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
        raise RuntimeError("Returnlight girdi özeti uyuşmuyor")
    print(json.dumps(data,indent=2))
